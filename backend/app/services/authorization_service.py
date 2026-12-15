"""AuthorizationService: role table, supplier scope and case-participant access.

The role table below is the single place the per-action minimum is encoded (LLD 6.1).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.clock import utcnow
from app.exceptions import ForbiddenError, NotFoundError
from app.models import OnboardingCase
from app.repositories.case_access_repository import CaseAccessRepository
from app.schemas.auth_schemas import CurrentUser

# Roles with read-wide staff views (LLD 10.1). Write authority still needs an explicit action grant.
READ_WIDE_ROLES = frozenset({"operations_user", "system_owner", "audit_reviewer"})

_STAFF = frozenset({
    "procurement_coordinator", "finance_tax_reviewer", "compliance_risk_reviewer",
    "operations_user", "system_owner", "audit_reviewer",
})
_ALL_CASE_READERS = _STAFF | {"supplier_user"}

# action -> base roles allowed. Role confers no gate authority beyond what is listed here.
ROLE_ACTIONS: dict[str, frozenset[str]] = {
    "case.read": _ALL_CASE_READERS,
    "case.create": frozenset({"supplier_user", "procurement_coordinator"}),
    "correlation.read": frozenset({"system_owner", "operations_user", "procurement_coordinator", "audit_reviewer"}),
    "participant.read": frozenset({"procurement_coordinator", "system_owner", "audit_reviewer", "administrator"}),
    "participant.assign": frozenset({"procurement_coordinator", "administrator"}),
    "participant.revoke": frozenset({"procurement_coordinator", "system_owner", "administrator"}),
    "registration.read": _ALL_CASE_READERS,
    "registration.submit": frozenset({"supplier_user", "procurement_coordinator"}),
    "registration.validation_request": frozenset({"procurement_coordinator", "system_owner"}),
    "registration.correction_request": frozenset({"finance_tax_reviewer", "compliance_risk_reviewer", "procurement_coordinator"}),
    "registration.record_validated": frozenset({"procurement_coordinator", "system_owner"}),
    "information.read": _ALL_CASE_READERS,
    "information.write": frozenset({"supplier_user", "procurement_coordinator"}),
    "information.confirm": frozenset({"supplier_user"}),
    "evidence.read": _ALL_CASE_READERS,
    "evidence.write": frozenset({"supplier_user", "procurement_coordinator"}),
    "prefill.request": frozenset({"supplier_user", "procurement_coordinator"}),
    "user.create": frozenset({"administrator"}),
    "audit.read": frozenset({"audit_reviewer", "system_owner", "operations_user"}),
    "audit.read_own_cases": frozenset({"procurement_coordinator"}),
    "audit.read_one": frozenset({"audit_reviewer", "system_owner"}),
    "kyc.read": _STAFF,
    "kyc.request": frozenset({"procurement_coordinator", "compliance_risk_reviewer", "system_owner"}),
    "kyc.override": frozenset({"compliance_risk_reviewer", "system_owner"}),
    "report.read": frozenset({"operations_user", "system_owner", "procurement_coordinator", "audit_reviewer"}),
    "supplier_status.read": _ALL_CASE_READERS,
    "task.read": _ALL_CASE_READERS,
    "task.assign": frozenset({"procurement_coordinator", "finance_tax_reviewer", "compliance_risk_reviewer", "operations_user", "system_owner"}),
    "task.disposition": frozenset({"finance_tax_reviewer", "compliance_risk_reviewer", "procurement_coordinator", "operations_user", "system_owner"}),
    "task.create": frozenset({"procurement_coordinator", "finance_tax_reviewer", "compliance_risk_reviewer", "system_owner"}),
    "manual_support.request": frozenset({"supplier_user", "procurement_coordinator", "finance_tax_reviewer", "compliance_risk_reviewer",
                                        "operations_user", "system_owner"}),
    "integration.read": frozenset({"system_owner", "operations_user", "audit_reviewer"}),
    "integration.retry": frozenset({"system_owner", "operations_user"}),
    "exception.read": frozenset({"system_owner", "operations_user", "finance_tax_reviewer", "compliance_risk_reviewer", "audit_reviewer"}),
    "exception.raise": frozenset({"system_owner", "operations_user", "procurement_coordinator", "finance_tax_reviewer", "compliance_risk_reviewer"}),
    "exception.assign": frozenset({"system_owner", "operations_user"}),
    "exception.fallback": frozenset({"system_owner", "operations_user", "procurement_coordinator"}),
    "exception.resolve": frozenset({"system_owner", "operations_user", "finance_tax_reviewer", "compliance_risk_reviewer"}),
    "itsm.read": _STAFF,
    "itsm.sync": frozenset({"procurement_coordinator", "system_owner", "operations_user"}),
    "notification.read": _ALL_CASE_READERS,
    "notification.dispatch": frozenset({"procurement_coordinator", "system_owner"}),
    "control_room.read": frozenset({"operations_user", "system_owner", "procurement_coordinator", "audit_reviewer"}),
}

# Roles that may act on any case for the listed write actions without being a named participant.
CASE_WIDE_ROLES = frozenset({"operations_user", "system_owner"})

# Actions an administrator may perform on any case without holding a case role.
ADMIN_CASE_ACTIONS = frozenset({"participant.read", "participant.assign", "participant.revoke"})


@dataclass(frozen=True)
class CaseScope:
    case: OnboardingCase
    participant_roles: tuple[str, ...]
    is_supplier_owner: bool


class AuthorizationService:
    def __init__(self, db: Session) -> None:
        self.cases = CaseAccessRepository(db)

    def require_role(self, user: CurrentUser, roles: tuple[str, ...] | frozenset[str]) -> None:
        if user.base_role not in roles:
            raise ForbiddenError()

    def can(self, user: CurrentUser, action: str) -> bool:
        return user.base_role in ROLE_ACTIONS.get(action, frozenset())

    def require_action(self, user: CurrentUser, action: str) -> None:
        if not self.can(user, action):
            raise ForbiddenError()

    def supplier_can_see(self, user: CurrentUser, case: OnboardingCase) -> bool:
        return user.supplier_org_id is not None and user.supplier_org_id == case.supplier_org_id

    def require_case_action(self, user: CurrentUser, case_id: uuid.UUID, action: str) -> CaseScope:
        """Like require_case_access, but operations and system-owner users act case-wide (no participant row needed)."""
        if user.base_role in CASE_WIDE_ROLES:
            case = self.cases.get_case(case_id)
            if case is None:
                raise NotFoundError()
            self.require_action(user, action)
            return CaseScope(case=case, participant_roles=(), is_supplier_owner=False)
        return self.require_case_access(user, case_id, action)

    def require_case_access(self, user: CurrentUser, case_id: uuid.UUID, action: str) -> CaseScope:
        case = self.cases.get_case(case_id)
        if case is None:
            raise NotFoundError()
        if user.base_role == "supplier_user":
            if not self.supplier_can_see(user, case):
                raise NotFoundError()  # never hints that another supplier's case exists
            self.require_action(user, action)
            return CaseScope(case=case, participant_roles=("supplier_user",), is_supplier_owner=True)
        if user.base_role == "administrator":
            if action not in ADMIN_CASE_ACTIONS:
                raise ForbiddenError()
            self.require_action(user, action)
            return CaseScope(case=case, participant_roles=(), is_supplier_owner=False)
        roles = tuple(self.cases.active_participant_roles(case_id, user.user_id, utcnow()))
        if not roles and not (user.base_role in READ_WIDE_ROLES and action.endswith(".read")):
            raise ForbiddenError()
        self.require_action(user, action)
        return CaseScope(case=case, participant_roles=roles, is_supplier_owner=False)
