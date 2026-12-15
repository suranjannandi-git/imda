"""ItsmService: correlated ITSM ticket coordination.

A ticket state (including Closed) is stored only in `itsm_links.ticket_state`. It is status information: this service never
reads or writes a lifecycle gate and never changes the case status.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.adapters.base import AdapterEvidence
from app.clock import utcnow
from app.exceptions import NotFoundError
from app.models import IntegrationWork, ItsmLink
from app.repositories.b3_repository import ItsmRepository
from app.repositories.work_repository import WorkRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import ItsmSyncRequest
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService
from app.services.exception_service import ExceptionService
from app.services.idempotency_service import IdempotencyService

STATES = ("Open", "In Progress", "Closed", "Unknown")


class ItsmService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ItsmRepository(db)
        self.work_repo = WorkRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)
        self.idem = IdempotencyService(db)

    def list_links(self, actor: CurrentUser, case_id: uuid.UUID) -> list[ItsmLink]:
        self.authz.require_case_action(actor, case_id, "itsm.read")
        return self.repo.for_case(case_id)

    def sync(self, actor: CurrentUser, case_id: uuid.UUID, body: ItsmSyncRequest, key: str | None) -> tuple[IntegrationWork, bool]:
        """Queue itsm_create_or_update. Returns (work, replayed). The adapter runs after commit (see work_runner)."""
        self.authz.require_case_action(actor, case_id, "itsm.sync")
        idem = self.idem.begin("itsm_sync", key, {"case": str(case_id), **body.model_dump()}, actor.user_id, case_id)
        if idem.replay:
            existing = self.work_repo.get(uuid.UUID(idem.result_reference or ""))
            if existing is None:
                raise NotFoundError()
            return existing, True
        work = OrchestratorAgent(self.db).sync_itsm(case_id=case_id, ticket_kind=body.ticket_kind, update_summary=body.update_summary,
                                                    correlation_id=actor.correlation_id)
        self.idem.complete(idem.record, 201, str(work.integration_work_id), work.integration_work_id)
        self.db.commit()
        return work, False

    # ------------------------------------------------------------------ adapter callbacks
    def build_request(self, work: IntegrationWork) -> dict[str, Any]:
        _, kind, summary = (work.request_summary_reference or "itsm:onboarding:").split(":", 2)
        case = self.repo.case(work.case_id)
        link = self.repo.latest(work.case_id, kind)
        return {"case_reference": case.case_reference if case else "", "ticket_kind": kind, "update_summary": summary,
                "ticket_reference": link.ticket_reference if link else None}

    def apply_result(self, work: IntegrationWork, evidence: AdapterEvidence) -> None:
        """Record the ticket link, or raise an exception with a manual fallback. Success is never inferred from a failure."""
        corr = work.correlation_id
        kind = (work.request_summary_reference or "itsm:onboarding:").split(":", 2)[1]
        if evidence.failure_class is not None or not evidence.external_reference:
            exc_type = "conflict" if evidence.failure_class == "conflict" else ("timeout" if "timeout" in evidence.outcome_summary.lower() else "unavailable")
            ExceptionService(self.db).raise_exception(
                case_id=work.case_id, exception_type=exc_type, failure_class=work.failure_class or evidence.failure_class or "dependency",
                accountable_queue="procurement_operations", correlation_id=corr, boundary_type="itsm", integration_work_id=work.integration_work_id,
                agent_action_id=work.agent_action_id,
                reconciliation_path="Procurement Operations records the ticket by the manual route; no ticket result is assumed")
            work.manual_fallback_status = "Requested"
            return
        state = str((evidence.payload or {}).get("ticket_state", "Unknown"))
        state = state if state in STATES else "Unknown"
        now = utcnow()
        link = self.repo.find(work.case_id, evidence.external_reference)
        if link is None:
            link = ItsmLink(case_id=work.case_id, integration_work_id=work.integration_work_id, agent_action_id=work.agent_action_id,
                            ticket_reference=evidence.external_reference, ticket_kind=kind, ticket_state=state, state_observed_at=now,
                            last_update_summary=evidence.outcome_summary[:300], correlation_id=corr)
            self.repo.add(link)
        else:
            link.ticket_state = state
            link.state_observed_at = now
            link.last_update_summary = evidence.outcome_summary[:300]
            link.integration_work_id = work.integration_work_id
        correlation = self.repo.correlation(work.case_id)
        if correlation is not None:
            correlation.itsm_ticket_reference = evidence.external_reference
            correlation.observed_at = now
        self.audit.record(AuditEventIn(
            case_id=work.case_id, event_type="itsm.link_recorded", entity_type="itsm_link", entity_id=str(link.itsm_link_id),
            actor_type="retained_system", outcome_class="integration_event", source_reference="ITSM Portal",
            purpose="Ticket status only", resulting_status=state, correlation_id=corr))
