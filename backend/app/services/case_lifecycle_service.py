"""CaseLifecycleService: case creation (supplier org reuse), correlation, Draft gate, holds, case views."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.context import get_correlation_id
from app.exceptions import ForbiddenError, NotFoundError
from app.models import CaseCorrelation, CaseParticipant, LifecycleGate, OnboardingCase, SupplierOrganization
from app.repositories.case_repository import CaseRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.schemas.case_schemas import OnboardingCaseCreate, OnboardingCaseOut, SupplierCaseOut
from app.services.audit_service import AuditService
from app.services.authorization_service import READ_WIDE_ROLES, AuthorizationService
from app.services.idempotency_service import IdempotencyService

GATE_OWNER = "Supplier submits; Supplier Lifecycle and MDG validate"
CASE_YEAR = 2026
FIRST_GENERATED_NUMBER = 5000  # above the seeded demo references


class CaseLifecycleService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CaseRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)
        self.idem = IdempotencyService(db)

    # ------------------------------------------------------------------ creation
    def _next_reference(self) -> str:
        number = FIRST_GENERATED_NUMBER + self.repo.count_cases()
        while self.repo.reference_exists(f"VO-{CASE_YEAR}-{number:06d}"):
            number += 1
        return f"VO-{CASE_YEAR}-{number:06d}"

    def _resolve_org(self, actor: CurrentUser, body: OnboardingCaseCreate) -> SupplierOrganization:
        if actor.base_role == "supplier_user":
            if body.supplier_org_id is not None and body.supplier_org_id != actor.supplier_org_id:
                raise ForbiddenError("A supplier user can create a case only for its own organisation")
            org = self.repo.find_org(actor.supplier_org_id) if actor.supplier_org_id else None
            if org is None:
                raise NotFoundError()
            return org
        if body.supplier_org_id is not None:
            org = self.repo.find_org(body.supplier_org_id)
            if org is None:
                raise NotFoundError("Supplier organisation not found")
            return org
        existing = self.repo.find_org_by_tax(body.tax_identifier, body.country_code.upper())
        if existing is not None:
            return existing
        org = SupplierOrganization(
            supplier_reference=f"SUP-{uuid.uuid4().hex[:12].upper()}", legal_entity_name=body.legal_entity_name,
            tax_identifier=body.tax_identifier, country_code=body.country_code.upper(),
        )
        self.repo.add(org)
        return org

    def create_case(self, actor: CurrentUser, body: OnboardingCaseCreate, idempotency_key: str | None) -> tuple[OnboardingCase, bool]:
        """Returns (case, replayed)."""
        self.authz.require_action(actor, "case.create")
        payload = body.model_dump(mode="json")
        idem = self.idem.begin("case_create", idempotency_key, payload, actor.user_id, None)
        if idem.replay:
            case = self.repo.get_case(uuid.UUID(idem.result_reference or ""))
            if case is None:
                raise NotFoundError()
            return case, True
        org = self._resolve_org(actor, body)
        case = OnboardingCase(
            case_reference=self._next_reference(), supplier_org_id=org.supplier_org_id, created_by_user_id=actor.user_id,
            next_action_text="Submit the entity identifiers", next_action_owner_role="supplier_user",
        )
        self.repo.add(case)
        self.repo.add(CaseCorrelation(case_id=case.case_id, supplier_reference=org.supplier_reference))
        self.repo.add(LifecycleGate(case_id=case.case_id, gate_type="registration", gate_status="Draft", accountable_owner=GATE_OWNER))
        if actor.base_role != "supplier_user":
            now = utcnow()
            self.repo.add(CaseParticipant(
                case_id=case.case_id, user_id=actor.user_id, participant_role=actor.base_role,
                assigned_by_user_id=actor.user_id, assigned_at=now, starts_at=now,
            ))
        self.audit.record(AuditEventIn(
            case_id=case.case_id, event_type="case.created", entity_type="onboarding_case", entity_id=str(case.case_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="system_event", resulting_status="Draft",
            source_reference=case.case_reference, correlation_id=actor.correlation_id,
        ))
        self.idem.complete(idem.record, 201, str(case.case_id))
        self.db.commit()
        return case, False

    # ------------------------------------------------------------------ views
    def project(self, actor: CurrentUser, case: OnboardingCase, gate_status: str | None) -> OnboardingCaseOut | SupplierCaseOut:
        view: OnboardingCaseOut | SupplierCaseOut
        if actor.base_role == "supplier_user":
            view = SupplierCaseOut.model_validate(case)
        else:
            view = OnboardingCaseOut.model_validate(case)
        view.registration_gate_status = gate_status
        return view

    def get_case(self, actor: CurrentUser, case_id: uuid.UUID) -> OnboardingCaseOut | SupplierCaseOut:
        scope = self.authz.require_case_access(actor, case_id, "case.read")
        gate = self.repo.get_gate(case_id)
        return self.project(actor, scope.case, gate.gate_status if gate else None)

    def list_cases(
        self, actor: CurrentUser, *, case_status: str | None, supplier_org_id: uuid.UUID | None, case_reference: str | None,
        supplier_lifecycle_reference: str | None, itsm_ticket_reference: str | None, master_data_reference: str | None,
        limit: int, offset: int,
    ) -> tuple[list[OnboardingCaseOut | SupplierCaseOut], int]:
        self.authz.require_action(actor, "case.read")
        own_org = actor.supplier_org_id if actor.base_role == "supplier_user" else None
        participant = None if actor.base_role in READ_WIDE_ROLES or actor.base_role == "supplier_user" else actor.user_id
        rows, total = self.repo.list_cases(
            supplier_org_id=own_org, participant_user_id=participant, now=utcnow(), case_status=case_status,
            filter_org=supplier_org_id, case_reference=case_reference, supplier_lifecycle_reference=supplier_lifecycle_reference,
            itsm_ticket_reference=itsm_ticket_reference, master_data_reference=master_data_reference, limit=limit, offset=offset,
        )
        statuses = self.repo.gate_statuses([r.case_id for r in rows])
        return [self.project(actor, r, statuses.get(r.case_id)) for r in rows], total

    def get_correlation(self, actor: CurrentUser, case_id: uuid.UUID) -> CaseCorrelation:
        self.authz.require_case_access(actor, case_id, "correlation.read")
        row = self.repo.get_correlation(case_id)
        if row is None:
            raise NotFoundError()
        if row.correlation_status == "Mismatch":
            self._flag_mismatch(case_id, row)
        return row

    def _flag_mismatch(self, case_id: uuid.UUID, row: CaseCorrelation) -> None:
        """A Mismatch is never repaired silently: one open correlation_mismatch exception goes to the system owner."""
        from app.repositories.task_repository import TaskRepository
        from app.services.exception_service import ExceptionService

        if TaskRepository(self.db).open_exception_of_type(case_id, "correlation_mismatch") is not None:
            return
        ExceptionService(self.db).raise_exception(
            case_id=case_id, exception_type="correlation_mismatch", failure_class="conflict", accountable_queue="system_owner",
            reconciliation_path="System owner reconciles the identifiers held by the retained systems",
            correlation_id=get_correlation_id(),
            disputed_facts_reference=f"correlation:{row.correlation_id}")
        self.db.commit()

    # ------------------------------------------------------------------ holds (called by owning services; caller commits)
    def set_hold(self, case_id: uuid.UUID, reason_code: str, explanation: str, next_action: str, owner_role: str,
                 owner_user_id: uuid.UUID | None = None, route_summary: str | None = None) -> None:
        case = self.repo.get_case(case_id)
        if case is None:
            raise NotFoundError()
        case.case_status = "Held"
        case.hold_reason_code = reason_code
        case.hold_explanation = explanation[:500]
        case.next_action_text = next_action[:500]
        case.next_action_owner_role = owner_role
        case.next_action_owner_user_id = owner_user_id
        case.exception_route_summary = route_summary[:300] if route_summary else case.exception_route_summary
        self.db.flush()

    def clear_hold(self, case_id: uuid.UUID, next_action: str | None, owner_role: str | None) -> None:
        case = self.repo.get_case(case_id)
        if case is None:
            raise NotFoundError()
        case.case_status = "Open"
        case.hold_reason_code = None
        case.hold_explanation = None
        case.exception_route_summary = None
        case.next_action_text = next_action
        case.next_action_owner_role = owner_role
        case.next_action_owner_user_id = None
        self.db.flush()
