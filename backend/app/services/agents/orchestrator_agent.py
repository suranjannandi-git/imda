"""OrchestratorAgent: routing, ITSM sync, notice dispatch, escalation and manual-fallback assistance.

Every method writes an `agent_actions` row with `advances_gate` false and an `agent_assistance` audit event. The agent has no
gate reference (no lifecycle gate import, no gate write) and no way to resolve an exception: resolution is a human act in
`ExceptionService.resolve`.
"""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy.orm import Session

from app.models import AgentAction, IntegrationWork, ReviewTask
from app.repositories.work_repository import AgentActionRepository
from app.schemas.audit_schemas import AuditEventIn
from app.services.audit_service import AuditService
from app.services.integration_work_service import IntegrationWorkService
from app.services.review_task_service import ReviewTaskService

PURPOSE_ROUTE = "Route an accountable action to its owner"


class OrchestratorAgent:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.actions = AgentActionRepository(db)
        self.audit = AuditService(db)
        self.review = ReviewTaskService(db)
        self.work = IntegrationWorkService(db)

    # ------------------------------------------------------------------ helpers
    def _action(self, case_id: uuid.UUID, action_type: str, output_class: str, explanation: str, corr: str) -> AgentAction:
        return self.actions.add(AgentAction(
            case_id=case_id, agent_type="orchestrator", action_type=action_type, output_class=output_class, action_status="Completed",
            explanation_reference=explanation[:300], advances_gate=False, correlation_id=corr))

    def _audit(self, case_id: uuid.UUID, action: AgentAction, event: str, corr: str, source: str, purpose: str, status: str | None = None,
               escalation: str | None = None) -> None:
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type=event, entity_type="agent_action", entity_id=str(action.agent_action_id), actor_type="agent",
            agent_type="orchestrator", outcome_class="agent_assistance", source_reference=source, purpose=purpose[:300],
            resulting_status=status, override_or_escalation=escalation, correlation_id=corr))

    # ------------------------------------------------------------------ operations
    def route_task(
        self, *, case_id: uuid.UUID, review_type: str, accountable_route: str, required_action_text: str, correlation_id: str,
        owner_user_id: uuid.UUID | None = None, exception_id: uuid.UUID | None = None, agent_action_id: uuid.UUID | None = None,
        supplier_visible: bool = False, supplier_safe_action_text: str | None = None, due_at: dt.datetime | None = None,
    ) -> ReviewTask:
        """Create the case-correlated task for an accountable owner. The task never decides anything."""
        action = self._action(case_id, "route_task", "routing_action", f"Routed {review_type} to {accountable_route}", correlation_id)
        task = self.review.create(
            case_id=case_id, review_type=review_type, accountable_route=accountable_route, required_action_text=required_action_text,
            correlation_id=correlation_id, owner_user_id=owner_user_id, exception_id=exception_id,
            agent_action_id=agent_action_id or action.agent_action_id, supplier_visible=supplier_visible,
            supplier_safe_action_text=supplier_safe_action_text, due_at=due_at)
        self._audit(case_id, action, "orchestrator.route_task", correlation_id, "Portal task routing", PURPOSE_ROUTE, "Open", accountable_route)
        return task

    def sync_itsm(self, *, case_id: uuid.UUID, ticket_kind: str, update_summary: str | None, correlation_id: str) -> IntegrationWork:
        """Queue the ITSM create-or-update work. The ticket is coordination evidence only."""
        action = self._action(case_id, "itsm_create_or_update", "routing_action", f"ITSM {ticket_kind} ticket create or update requested",
                              correlation_id)
        work = self.work.queue(
            case_id=case_id, boundary_type="itsm", work_type="itsm_create_or_update", initiating_component="orchestrator_agent",
            correlation_id=correlation_id, request_ref=f"itsm:{ticket_kind}:{(update_summary or '')[:200]}", agent_action_id=action.agent_action_id)
        self._audit(case_id, action, "orchestrator.itsm_sync", correlation_id, "ITSM Portal", "Coordinate the ITSM ticket with the case", "Queued")
        return work

    def dispatch_notice(self, *, case_id: uuid.UUID, template_key: str, channel: str, permitted: bool, correlation_id: str,
                        request_ref: str) -> tuple[AgentAction, IntegrationWork | None]:
        """Record the dispatch decision; queue provider work only when the channel is permitted (template text only)."""
        verdict = "queued" if permitted else "suppressed: channel not permitted"
        action = self._action(case_id, "notification_dispatch", "communication", f"Notice {template_key} on {channel} {verdict}", correlation_id)
        work = None
        if permitted:
            work = self.work.queue(
                case_id=case_id, boundary_type="notification_provider", work_type="notification_dispatch",
                initiating_component="orchestrator_agent", correlation_id=correlation_id, request_ref=request_ref,
                agent_action_id=action.agent_action_id)
        self._audit(case_id, action, "orchestrator.notice_dispatch", correlation_id, "Notification provider",
                    "Tell the supplier a status update is available", "Queued" if permitted else "Suppressed")
        return action, work

    def escalate(self, *, case_id: uuid.UUID, correlation_id: str, reason: str, queue: str) -> AgentAction:
        action = self._action(case_id, "escalation", "escalation", f"Escalated to {queue}: {reason}", correlation_id)
        self._audit(case_id, action, "orchestrator.escalation", correlation_id, "Portal exception handling", reason, "Escalated", queue)
        return action

    def start_manual_fallback(self, *, case_id: uuid.UUID, correlation_id: str, reference: str) -> AgentAction:
        action = self._action(case_id, "manual_fallback_start", "escalation", f"Manual fallback started: {reference}", correlation_id)
        self._audit(case_id, action, "orchestrator.manual_fallback_start", correlation_id, "Portal exception handling",
                    "Start the manual fallback path", "Manual Fallback Active")
        return action
