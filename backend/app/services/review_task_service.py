"""ReviewTaskService: create, list, assign, accountable disposition, manual-support request, supplier projection."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import DuplicateError, ForbiddenError, InvalidTransitionError, NotFoundError, ValidationFailedError
from app.models import ReviewTask
from app.repositories.case_repository import CaseRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.user_repository import UserRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b3_schemas import ManualSupportRequest, ReviewTaskCreate, ReviewTaskDisposition, ReviewTaskOut
from app.schemas.registration_schemas import SupplierTaskOut
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService
from app.services.idempotency_service import IdempotencyService
from app.services.routing import MANUAL_SUPPORT_PREFIX, OWN_ROUTES, ROUTE_ROLE, ROUTE_ROLES, WIDE_TASK_ROLES

SUPPORT_SUPPLIER_TEXT = "Your request for help was received. Support will contact you by the route you prefer."


class ReviewTaskService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TaskRepository(db)
        self.cases = CaseRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)
        self.idem = IdempotencyService(db)
        self.users = UserRepository(db)

    # ------------------------------------------------------------------ creation (also used by the agents via the Orchestrator)
    def create(
        self, *, case_id: uuid.UUID, review_type: str, accountable_route: str, required_action_text: str, correlation_id: str,
        owner_user_id: uuid.UUID | None = None, exception_id: uuid.UUID | None = None, agent_action_id: uuid.UUID | None = None,
        supplier_visible: bool = False, supplier_safe_action_text: str | None = None, actor_user_id: uuid.UUID | None = None,
        due_at: dt.datetime | None = None,
    ) -> ReviewTask:
        gate = self.cases.get_gate(case_id)
        if gate is None:
            raise NotFoundError()
        if owner_user_id is None and accountable_route in ROUTE_ROLE:
            owner_user_id = self.cases.active_participant_user(case_id, ROUTE_ROLE[accountable_route], utcnow())
        task = ReviewTask(
            case_id=case_id, gate_id=gate.gate_id, exception_id=exception_id, agent_action_id=agent_action_id,
            review_type=review_type, accountable_route=accountable_route, owner_user_id=owner_user_id,
            required_action_text=required_action_text[:500], supplier_visible=supplier_visible,
            supplier_safe_action_text=supplier_safe_action_text, due_at=due_at, correlation_id=correlation_id,
        )
        self.repo.add(task)
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type="review_task.created", entity_type="review_task", entity_id=str(task.task_id),
            actor_type="user" if actor_user_id else "system", actor_user_id=actor_user_id, outcome_class="system_event",
            resulting_status="Open", purpose=review_type, override_or_escalation=accountable_route, correlation_id=correlation_id,
        ))
        return task

    def open_count(self, case_id: uuid.UUID, review_type: str | None = None, route: str | None = None) -> int:
        return self.repo.open_count(case_id, review_type, route)

    @staticmethod
    def supplier_projection(tasks: list[ReviewTask]) -> list[SupplierTaskOut]:
        """Only supplier-visible tasks, and only the template-safe fields."""
        return [
            SupplierTaskOut(task_id=t.task_id, case_id=t.case_id, review_type=t.review_type, task_status=t.task_status,
                            supplier_safe_action_text=t.supplier_safe_action_text, created_at=t.created_at)
            for t in tasks if t.supplier_visible
        ]

    # ------------------------------------------------------------------ views
    def _view(self, actor: CurrentUser, task: ReviewTask) -> ReviewTaskOut | SupplierTaskOut:
        if actor.base_role == "supplier_user":
            return self.supplier_projection([task])[0]
        return ReviewTaskOut.model_validate(task)

    def _visible(self, actor: CurrentUser, task: ReviewTask) -> None:
        if actor.base_role == "supplier_user":
            case = self.cases.get_case(task.case_id)
            if case is None or not self.authz.supplier_can_see(actor, case) or not task.supplier_visible:
                raise NotFoundError()
            return
        if actor.base_role in WIDE_TASK_ROLES or task.owner_user_id == actor.user_id:
            return
        if actor.base_role == "procurement_coordinator" and self.repo.is_active_participant(actor.user_id, task.case_id):
            return  # a coordinator reads every task on the cases they participate in
        if task.accountable_route not in OWN_ROUTES.get(actor.base_role, frozenset()):
            raise ForbiddenError()

    def _get(self, task_id: uuid.UUID) -> ReviewTask:
        task = self.repo.get(task_id)
        if task is None:
            raise NotFoundError()
        return task

    def list_tasks(
        self, actor: CurrentUser, *, case_id: uuid.UUID | None, task_status: str | None, review_type: str | None, route: str | None,
        owner_user_id: uuid.UUID | None, overdue: bool, limit: int, offset: int,
    ) -> tuple[list[ReviewTaskOut | SupplierTaskOut], int]:
        self.authz.require_action(actor, "task.read")
        supplier = actor.base_role == "supplier_user"
        scoped = not supplier and actor.base_role not in WIDE_TASK_ROLES
        rows, total = self.repo.list_tasks(
            case_id=case_id, task_status=task_status, review_type=review_type, route=route, owner_user_id=owner_user_id, overdue=overdue,
            now=utcnow(), supplier_org_id=actor.supplier_org_id if supplier else None,
            staff_user_id=actor.user_id if scoped else None, staff_routes=OWN_ROUTES.get(actor.base_role) if scoped else None,
            limit=limit, offset=offset,
            participant_user_id=actor.user_id if actor.base_role == "procurement_coordinator" else None)
        if supplier and actor.supplier_org_id is None:
            return [], 0
        return [self._view(actor, r) for r in rows], total

    def get_task(self, actor: CurrentUser, task_id: uuid.UUID) -> ReviewTaskOut | SupplierTaskOut:
        self.authz.require_action(actor, "task.read")
        task = self._get(task_id)
        self._visible(actor, task)
        return self._view(actor, task)

    # ------------------------------------------------------------------ assign
    def _check_owner(self, route: str, owner_user_id: uuid.UUID) -> None:
        owner = self.users.get(owner_user_id)
        if owner is None or owner.access_status != "Active":
            raise ValidationFailedError("The owner must be an active user")
        if owner.base_role not in ROUTE_ROLES.get(route, frozenset()):
            raise InvalidTransitionError("The owner must hold the role that matches the accountable route")

    def assign(self, actor: CurrentUser, task_id: uuid.UUID, owner_user_id: uuid.UUID) -> ReviewTaskOut:
        self.authz.require_action(actor, "task.assign")
        task = self._get(task_id)
        self.authz.require_case_action(actor, task.case_id, "task.assign")
        if actor.base_role not in WIDE_TASK_ROLES and actor.base_role not in ROUTE_ROLES.get(task.accountable_route, frozenset()) \
                and actor.base_role != "procurement_coordinator":
            raise ForbiddenError()
        if task.task_status in ("Dispositioned", "Cancelled"):
            raise InvalidTransitionError(f"A {task.task_status} task cannot be assigned")
        self._check_owner(task.accountable_route, owner_user_id)
        if task.owner_user_id == owner_user_id and task.task_status == "In Progress":
            return ReviewTaskOut.model_validate(task)
        prior = task.task_status
        task.owner_user_id = owner_user_id
        task.task_status = "In Progress"
        self.audit.record(AuditEventIn(
            case_id=task.case_id, event_type="review_task.assigned", entity_type="review_task", entity_id=str(task.task_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="system_event", prior_status=prior,
            resulting_status=task.task_status, purpose=task.review_type, correlation_id=actor.correlation_id))
        self.db.commit()
        return ReviewTaskOut.model_validate(task)

    # ------------------------------------------------------------------ disposition (accountable human outcome)
    def disposition(self, actor: CurrentUser, task_id: uuid.UUID, body: ReviewTaskDisposition, key: str | None) -> ReviewTaskOut:
        """A named human of the task's accountable route records the outcome. It never sets Validated and resolves no exception."""
        self.authz.require_action(actor, "task.disposition")
        task = self._get(task_id)
        allowed = ROUTE_ROLES.get(task.accountable_route, frozenset()) | {"system_owner"}
        if actor.base_role not in allowed:
            raise ForbiddenError()
        self.authz.require_case_action(actor, task.case_id, "task.disposition")
        payload = {"task": str(task_id), **body.model_dump()}
        idem = self.idem.begin("review_task_disposition", key, payload, actor.user_id, task.case_id)
        if idem.replay:
            return ReviewTaskOut.model_validate(task)
        if task.task_status in ("Dispositioned", "Cancelled"):
            raise InvalidTransitionError(f"A {task.task_status} task cannot be dispositioned")
        prior = task.task_status
        now = utcnow()
        task.task_status = "Dispositioned"
        task.disposition_code = body.disposition_code
        task.disposition_note = body.disposition_note
        task.dispositioned_by_user_id = actor.user_id
        task.dispositioned_at = now
        if task.owner_user_id is None:
            task.owner_user_id = actor.user_id
        self.audit.record(AuditEventIn(
            case_id=task.case_id, event_type="review_task.dispositioned", entity_type="review_task", entity_id=str(task.task_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="accountable_human_outcome", prior_status=prior,
            resulting_status="Dispositioned", purpose=task.review_type,
            accountable_outcome=f"{body.disposition_code} recorded by {actor.login_name}"[:200], reason_reference=body.disposition_note[:300],
            correlation_id=actor.correlation_id))
        self.idem.complete(idem.record, 200, str(task.task_id))
        self.db.commit()
        return ReviewTaskOut.model_validate(task)

    # ------------------------------------------------------------------ staff-created task and manual support
    def create_for_case(self, actor: CurrentUser, case_id: uuid.UUID, body: ReviewTaskCreate) -> ReviewTaskOut:
        self.authz.require_case_action(actor, case_id, "task.create")
        if body.supplier_visible and not body.supplier_safe_action_text:
            raise ValidationFailedError("supplier_safe_action_text is required when supplier_visible is true")
        if self.repo.open_count(case_id, review_type=body.review_type) > 0:
            raise DuplicateError("An open task of this type already exists on the case")
        if body.owner_user_id is not None:
            self._check_owner(body.accountable_route, body.owner_user_id)
        if body.exception_id is not None:
            exc = self.repo.get_exception(body.exception_id)
            if exc is None or exc.case_id != case_id:
                raise ValidationFailedError("The exception does not belong to this case")
        task = self.create(
            case_id=case_id, review_type=body.review_type, accountable_route=body.accountable_route,
            required_action_text=body.required_action_text, correlation_id=actor.correlation_id, owner_user_id=body.owner_user_id,
            exception_id=body.exception_id, supplier_visible=body.supplier_visible,
            supplier_safe_action_text=body.supplier_safe_action_text, actor_user_id=actor.user_id, due_at=body.due_at)
        self.db.commit()
        return ReviewTaskOut.model_validate(task)

    def manual_support(self, actor: CurrentUser, case_id: uuid.UUID, body: ManualSupportRequest) -> tuple[ReviewTaskOut | SupplierTaskOut, bool]:
        """Returns (task, created). An open manual-support task is returned as-is (200). No gate is advanced."""
        self.authz.require_case_access(actor, case_id, "manual_support.request")
        existing = self.repo.open_manual_support(case_id, MANUAL_SUPPORT_PREFIX)
        if existing is not None:
            return self._view(actor, existing), False
        text = f"{MANUAL_SUPPORT_PREFIX} from {actor.login_name}: {body.reason_text}"
        if body.preferred_contact:
            text += f" (contact: {body.preferred_contact})"
        task = self.create(
            case_id=case_id, review_type="delivery_followup", accountable_route="procurement_operations", required_action_text=text,
            correlation_id=actor.correlation_id, supplier_visible=True, supplier_safe_action_text=SUPPORT_SUPPLIER_TEXT,
            actor_user_id=actor.user_id)
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type="manual_support.requested", entity_type="review_task", entity_id=str(task.task_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="system_event", resulting_status="Open",
            purpose="Accessible manual support route", correlation_id=actor.correlation_id))
        self.db.commit()
        return self._view(actor, task), True
