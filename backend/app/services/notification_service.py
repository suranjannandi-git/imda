"""NotificationService: template-only notices with consent-aware channel selection and failure follow-up."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.adapters.base import AdapterEvidence
from app.exceptions import NotFoundError, ValidationFailedError
from app.models import IntegrationWork, NotificationDelivery
from app.repositories.b3_repository import NotificationRepository
from app.repositories.case_repository import CaseRepository
from app.repositories.work_repository import WorkRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import NotificationDispatchRequest, NotificationOut, SupplierNotificationOut
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService
from app.services.exception_service import ExceptionService
from app.services.idempotency_service import IdempotencyService
from app.services.policy_service import PolicyService

PORTAL = "portal_inbox"
SUPPLIER_FOLLOWUP_TEXT = "A status update is available in your portal inbox."


class NotificationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = NotificationRepository(db)
        self.cases = CaseRepository(db)
        self.work_repo = WorkRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)
        self.idem = IdempotencyService(db)
        self.policy = PolicyService(db)

    # ------------------------------------------------------------------ reads
    def list_notifications(self, actor: CurrentUser, case_id: uuid.UUID, delivery_status: str | None, channel: str | None,
                           limit: int, offset: int) -> tuple[list[NotificationOut | SupplierNotificationOut], int]:
        self.authz.require_case_action(actor, case_id, "notification.read")
        supplier = actor.base_role == "supplier_user"
        rows, total = self.repo.list_for_case(case_id, delivery_status, channel, actor.user_id if supplier else None, limit, offset)
        if not supplier:
            return [NotificationOut.model_validate(r) for r in rows], total
        views: list[NotificationOut | SupplierNotificationOut] = []
        for r in rows:
            template = self.repo.template(r.template_key)
            views.append(SupplierNotificationOut(
                delivery_id=r.delivery_id, case_id=r.case_id, channel=r.channel, delivery_status=r.delivery_status,
                subject_text=template.subject_text if template else "", body_text=template.body_text if template else "",
                return_link_path=r.return_link_path, queued_at=r.queued_at))
        return views, total

    # ------------------------------------------------------------------ dispatch
    def _channel_permitted(self, channel: str) -> tuple[bool, str]:
        """Consent policy open -> only the portal inbox is sent; other channels are stored as Suppressed."""
        view = self.policy.get("notification.channel_consent")
        if view is None or view.is_open:
            return channel == PORTAL, "notification.channel_consent: open decision, portal_inbox only"
        return True, f"notification.channel_consent: {view.value_status}"

    def dispatch(self, actor: CurrentUser, case_id: uuid.UUID, body: NotificationDispatchRequest, key: str | None) -> tuple[NotificationDelivery, IntegrationWork | None]:
        """Returns (delivery, work to run after commit). Free text is never accepted: only an approved template key."""
        self.authz.require_case_action(actor, case_id, "notification.dispatch")
        idem = self.idem.begin("notification_dispatch", key, {"case": str(case_id), **body.model_dump(mode="json")}, actor.user_id, case_id)
        if idem.replay:
            existing = self.repo.get(uuid.UUID(idem.result_reference or ""))
            if existing is None:
                raise NotFoundError()
            return existing, None
        template = self.repo.template(body.template_key)
        if template is None:
            raise ValidationFailedError("template_key must name an approved message template")
        if template.contains_internal_detail or template.represents_approval:
            raise ValidationFailedError("This template cannot be sent to a supplier")
        case = self.cases.get_case(case_id)
        recipient = self.repo.user(body.recipient_user_id)
        if case is None or recipient is None or recipient.access_status != "Active":
            raise NotFoundError()
        is_supplier_side = recipient.supplier_org_id is not None
        if is_supplier_side and recipient.supplier_org_id != case.supplier_org_id:
            raise ValidationFailedError("The recipient does not belong to this case")
        link = f"/supplier/cases/{case_id}/status" if is_supplier_side else f"/staff/cases/{case_id}"
        permitted, consent_note = self._channel_permitted(body.channel)
        corr = actor.correlation_id
        delivery = NotificationDelivery(
            case_id=case_id, recipient_user_id=recipient.user_id, template_key=body.template_key, channel=body.channel,
            delivery_status="Queued" if permitted else "Suppressed", consent_reference=consent_note[:160], return_link_path=link,
            correlation_id=corr)
        self.repo.add(delivery)
        action, work = OrchestratorAgent(self.db).dispatch_notice(
            case_id=case_id, template_key=body.template_key, channel=body.channel, permitted=permitted, correlation_id=corr,
            request_ref=f"notice:{delivery.delivery_id}")
        delivery.agent_action_id = action.agent_action_id
        if work is not None:
            delivery.integration_work_id = work.integration_work_id
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type="notification.queued" if permitted else "notification.suppressed", entity_type="notification_delivery",
            entity_id=str(delivery.delivery_id), actor_type="user", actor_user_id=actor.user_id, outcome_class="system_event",
            purpose=body.template_key, resulting_status=delivery.delivery_status, reason_reference=consent_note[:300], correlation_id=corr))
        self.idem.complete(idem.record, 201, str(delivery.delivery_id), work.integration_work_id if work else None)
        self.db.commit()
        return delivery, work

    # ------------------------------------------------------------------ adapter callbacks
    def build_request(self, work: IntegrationWork) -> dict[str, Any]:
        delivery = self.repo.for_work(work.integration_work_id)
        if delivery is None:
            return {"channel": None}
        return {"delivery_id": str(delivery.delivery_id), "channel": delivery.channel, "template_key": delivery.template_key,
                "return_link_path": delivery.return_link_path}

    def apply_result(self, work: IntegrationWork, evidence: AdapterEvidence) -> None:
        """Delivered on success. A failure records the reason and creates the follow-up task and exception in this transaction."""
        delivery = self.repo.for_work(work.integration_work_id)
        if delivery is None:
            return
        corr = work.correlation_id
        if evidence.failure_class is None:
            delivery.delivery_status = "Delivered"
            delivery.provider_reference = evidence.external_reference
            delivery.sent_at = evidence.requested_at
            delivery.delivered_at = evidence.responded_at
            self.audit.record(AuditEventIn(
                case_id=work.case_id, event_type="notification.delivered", entity_type="notification_delivery",
                entity_id=str(delivery.delivery_id), actor_type="retained_system", outcome_class="integration_event",
                source_reference="Notification provider", resulting_status="Delivered", correlation_id=corr))
            return
        delivery.delivery_status = "Failed"
        delivery.failure_reason = evidence.outcome_summary[:300]
        delivery.sent_at = evidence.requested_at
        exc = ExceptionService(self.db).raise_exception(
            case_id=work.case_id, exception_type="delivery_failure", failure_class=work.failure_class or "dependency",
            accountable_queue="procurement_operations", correlation_id=corr, boundary_type="notification_provider",
            integration_work_id=work.integration_work_id, agent_action_id=work.agent_action_id,
            reconciliation_path="Procurement Operations contacts the supplier by another permitted route")
        task = OrchestratorAgent(self.db).route_task(
            case_id=work.case_id, review_type="delivery_followup", accountable_route="procurement_operations",
            required_action_text=f"Notification follow-up ({delivery.channel} not delivered): contact the supplier by another permitted route",
            correlation_id=corr, exception_id=exc.exception_id, agent_action_id=work.agent_action_id)
        delivery.followup_task_id = task.task_id
        self.audit.record(AuditEventIn(
            case_id=work.case_id, event_type="notification.delivery_failed", severity="warning", entity_type="notification_delivery",
            entity_id=str(delivery.delivery_id), actor_type="system", outcome_class="integration_event", source_reference="Notification provider",
            resulting_status="Failed", reason_reference=delivery.failure_reason, correlation_id=corr))
