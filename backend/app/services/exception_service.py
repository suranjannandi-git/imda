"""ExceptionService: raise, list, assign owner, manual fallback and human resolution of exception reconciliations."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import DuplicateError, ForbiddenError, InvalidTransitionError, NotFoundError, ValidationFailedError
from app.models import ExceptionReconciliation
from app.repositories.case_repository import CaseRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.user_repository import UserRepository
from app.repositories.work_repository import WorkRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import ExceptionCreate, ExceptionResolve, ManualFallbackStart
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService
from app.services.case_lifecycle_service import CaseLifecycleService
from app.services.routing import ROUTE_ROLE, ROUTE_ROLES

RESOLVER_TYPES = ("human", "retained_system")
QUEUE_ONLY_ROLES = {"finance_tax_reviewer": "finance_tax", "compliance_risk_reviewer": "compliance_risk"}


class ExceptionService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TaskRepository(db)
        self.cases = CaseRepository(db)
        self.users = UserRepository(db)
        self.work = WorkRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)

    # ------------------------------------------------------------------ raise (services and people)
    def raise_exception(
        self, *, case_id: uuid.UUID, exception_type: str, failure_class: str, accountable_queue: str, reconciliation_path: str,
        correlation_id: str, boundary_type: str | None = None, integration_work_id: uuid.UUID | None = None,
        agent_action_id: uuid.UUID | None = None, disputed_facts_reference: str | None = None,
        owner_user_id: uuid.UUID | None = None, actor_user_id: uuid.UUID | None = None,
    ) -> ExceptionReconciliation:
        """Create the exception with an owner from the case participants, else the system_owner queue."""
        now = utcnow()
        queue = accountable_queue
        owner = owner_user_id or self.cases.active_participant_user(case_id, ROUTE_ROLE.get(accountable_queue, "system_owner"), now)
        if owner is None:
            queue = "system_owner"
            owner = self.cases.active_participant_user(case_id, "system_owner", now) or self.users.first_active_with_role("system_owner")
        row = ExceptionReconciliation(
            case_id=case_id, integration_work_id=integration_work_id, agent_action_id=agent_action_id,
            exception_type=exception_type, failure_class=failure_class, boundary_type=boundary_type,
            accountable_queue=queue, reconciliation_path=reconciliation_path[:500], reconciliation_owner_user_id=owner,
            resolution_status="Owner Assigned" if owner else "Open", owner_assigned_at=now if owner else None,
            disputed_facts_reference=disputed_facts_reference, correlation_id=correlation_id, raised_at=now,
        )
        self.repo.add(row)
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type="exception.raised", severity="warning", entity_type="exception", entity_id=str(row.exception_id),
            actor_type="user" if actor_user_id else "system", actor_user_id=actor_user_id, outcome_class="integration_event",
            resulting_status=row.resolution_status, purpose=exception_type, override_or_escalation=queue, correlation_id=correlation_id,
        ))
        return row

    def create(self, actor: CurrentUser, body: ExceptionCreate) -> ExceptionReconciliation:
        """A person raises an exception. The Orchestrator records an escalation action. No gate moves."""
        self.authz.require_action(actor, "exception.raise")
        self.authz.require_case_action(actor, body.case_id, "exception.raise")
        if body.integration_work_id is not None:
            work = self.work.get(body.integration_work_id)
            if work is None or work.case_id != body.case_id:
                raise NotFoundError()
            if self.repo.open_exception_for_work(body.integration_work_id, body.exception_type) is not None:
                raise DuplicateError("An open exception of this type already exists for the integration work")
        if body.reconciliation_owner_user_id is not None:
            self._check_owner(body.accountable_queue, body.reconciliation_owner_user_id)
        corr = actor.correlation_id
        action = OrchestratorAgent(self.db).escalate(case_id=body.case_id, correlation_id=corr, reason=body.exception_type,
                                                     queue=body.accountable_queue)
        row = self.raise_exception(
            case_id=body.case_id, exception_type=body.exception_type, failure_class=body.failure_class,
            accountable_queue=body.accountable_queue, reconciliation_path=body.reconciliation_path, correlation_id=corr,
            boundary_type=body.boundary_type, integration_work_id=body.integration_work_id,
            agent_action_id=body.agent_action_id or action.agent_action_id, disputed_facts_reference=body.disputed_facts_reference,
            owner_user_id=body.reconciliation_owner_user_id, actor_user_id=actor.user_id)
        case = self.cases.get_case(body.case_id)
        if case is not None and case.case_status == "Open":
            CaseLifecycleService(self.db).set_hold(
                body.case_id, "integration_uncertainty", f"Exception raised: {body.exception_type}", "Reconcile the exception",
                ROUTE_ROLE.get(row.accountable_queue, "system_owner"), row.reconciliation_owner_user_id,
                f"{row.accountable_queue}: {row.reconciliation_path}")
        self.db.commit()
        return row

    # ------------------------------------------------------------------ reads
    def _get(self, exception_id: uuid.UUID) -> ExceptionReconciliation:
        row = self.repo.get_exception(exception_id)
        if row is None:
            raise NotFoundError()
        return row

    def _queue_scope(self, actor: CurrentUser) -> frozenset[str] | None:
        queue = QUEUE_ONLY_ROLES.get(actor.base_role)
        return frozenset({queue}) if queue else None

    def list_exceptions(self, actor: CurrentUser, *, case_id: uuid.UUID | None, resolution_status: str | None, exception_type: str | None,
                        queue: str | None, boundary_type: str | None, unassigned_only: bool, limit: int, offset: int
                        ) -> tuple[list[ExceptionReconciliation], int]:
        self.authz.require_action(actor, "exception.read")
        return self.repo.list_exceptions(
            case_id=case_id, resolution_status=resolution_status, exception_type=exception_type, queue=queue, boundary_type=boundary_type,
            unassigned_only=unassigned_only, only_queues=self._queue_scope(actor), limit=limit, offset=offset)

    def get_exception(self, actor: CurrentUser, exception_id: uuid.UUID) -> ExceptionReconciliation:
        self.authz.require_action(actor, "exception.read")
        row = self._get(exception_id)
        scope = self._queue_scope(actor)
        if scope is not None and row.accountable_queue not in scope:
            raise ForbiddenError()
        return row

    # ------------------------------------------------------------------ owner
    def _check_owner(self, queue: str, owner_user_id: uuid.UUID) -> None:
        owner = self.users.get(owner_user_id)
        if owner is None or owner.access_status != "Active":
            raise ValidationFailedError("The owner must be an active user")
        allowed = ROUTE_ROLES.get(queue, frozenset()) | {"system_owner"}
        if owner.base_role not in allowed:
            raise InvalidTransitionError("The owner must hold a role within the exception's accountable queue")

    def assign_owner(self, actor: CurrentUser, exception_id: uuid.UUID, owner_user_id: uuid.UUID) -> ExceptionReconciliation:
        self.authz.require_action(actor, "exception.assign")
        row = self._get(exception_id)
        if row.resolution_status == "Resolved":
            raise InvalidTransitionError("A resolved exception cannot be reassigned")
        self._check_owner(row.accountable_queue, owner_user_id)
        if row.reconciliation_owner_user_id == owner_user_id:
            return row
        row.reconciliation_owner_user_id = owner_user_id
        row.owner_assigned_at = utcnow()
        if row.resolution_status == "Open":
            row.resolution_status = "Owner Assigned"
        self.audit.record(AuditEventIn(
            case_id=row.case_id, event_type="exception.owner_assigned", entity_type="exception", entity_id=str(row.exception_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="system_event", resulting_status=row.resolution_status,
            correlation_id=actor.correlation_id))
        self.db.commit()
        return row

    # ------------------------------------------------------------------ manual fallback
    def start_fallback(self, actor: CurrentUser, exception_id: uuid.UUID, body: ManualFallbackStart) -> ExceptionReconciliation:
        self.authz.require_action(actor, "exception.fallback")
        row = self._get(exception_id)
        self.authz.require_case_action(actor, row.case_id, "exception.fallback")
        if row.resolution_status == "Resolved":
            raise InvalidTransitionError("A resolved exception cannot start a manual fallback")
        if row.resolution_status == "Manual Fallback Active":
            return row
        row.manual_fallback_reference = body.manual_fallback_reference
        row.escalation_reference = body.escalation_reference or row.escalation_reference
        row.resolution_status = "Manual Fallback Active"
        if row.reconciliation_owner_user_id is None:
            row.reconciliation_owner_user_id = self.users.first_active_with_role("system_owner")
            row.owner_assigned_at = utcnow() if row.reconciliation_owner_user_id else None
        if row.integration_work_id is not None:
            work = self.work.get(row.integration_work_id)
            if work is not None and work.work_status != "Succeeded":
                work.manual_fallback_status = "Active"
                if work.work_status in ("Failed", "Timed Out", "Conflict", "Needs Reconciliation"):
                    work.work_status = "Manual Fallback"
        OrchestratorAgent(self.db).start_manual_fallback(case_id=row.case_id, correlation_id=actor.correlation_id,
                                                         reference=body.manual_fallback_reference)
        self.audit.record(AuditEventIn(
            case_id=row.case_id, event_type="exception.manual_fallback_started", entity_type="exception", entity_id=str(row.exception_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="system_event", resulting_status=row.resolution_status,
            reason_reference=body.manual_fallback_reference[:300], correlation_id=actor.correlation_id))
        self.db.commit()
        return row

    # ------------------------------------------------------------------ resolution (human only)
    def resolve(self, actor: CurrentUser, exception_id: uuid.UUID, body: ExceptionResolve) -> ExceptionReconciliation:
        """Only a named human records the resolution; the resolver type is human or retained_system. No gate is set."""
        self.authz.require_action(actor, "exception.resolve")
        if body.resolved_by_type not in RESOLVER_TYPES:
            raise ValidationFailedError("resolved_by_type must be human or retained_system")
        row = self._get(exception_id)
        scope = self._queue_scope(actor)
        if scope is not None and row.accountable_queue not in scope:
            raise ForbiddenError()
        if row.resolution_status == "Resolved":
            return row
        prior = row.resolution_status
        row.resolution_status = "Resolved"
        row.resolution_summary = body.resolution_summary
        row.resolved_by_type = body.resolved_by_type
        row.resolved_by_user_id = actor.user_id
        row.resolved_at = utcnow()
        if row.integration_work_id is not None:
            work = self.work.get(row.integration_work_id)
            if work is not None and work.manual_fallback_status in ("Requested", "Active"):
                work.manual_fallback_status = "Completed"
        self.audit.record(AuditEventIn(
            case_id=row.case_id, event_type="exception.resolved", entity_type="exception", entity_id=str(row.exception_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="accountable_human_outcome", prior_status=prior,
            resulting_status="Resolved", accountable_outcome=f"Resolved by {body.resolved_by_type}: {actor.login_name}"[:200],
            reason_reference=body.resolution_summary[:300], correlation_id=actor.correlation_id))
        self.db.commit()
        return row
