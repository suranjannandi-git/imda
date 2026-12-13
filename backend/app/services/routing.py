"""Accountable-route tables shared by the B3 services (no imports from other services)."""

from __future__ import annotations

import datetime as dt

# route / queue -> the staff role that holds it for owner lookup
ROUTE_ROLE = {
    "finance_tax": "finance_tax_reviewer", "compliance_risk": "compliance_risk_reviewer",
    "procurement_operations": "procurement_coordinator", "operations": "operations_user", "system_owner": "system_owner",
}
# route / queue -> roles that may be assigned as owner (the role matching the route)
ROUTE_ROLES: dict[str, frozenset[str]] = {
    "finance_tax": frozenset({"finance_tax_reviewer"}),
    "compliance_risk": frozenset({"compliance_risk_reviewer"}),
    "supplier": frozenset({"procurement_coordinator"}),
    "procurement_operations": frozenset({"procurement_coordinator", "operations_user"}),
    "operations": frozenset({"operations_user"}),
    "system_owner": frozenset({"system_owner"}),
}
# staff role -> routes whose tasks the role sees without owning them
OWN_ROUTES: dict[str, frozenset[str]] = {
    "finance_tax_reviewer": frozenset({"finance_tax"}),
    "compliance_risk_reviewer": frozenset({"compliance_risk"}),
    "procurement_coordinator": frozenset({"procurement_operations", "supplier"}),
}
WIDE_TASK_ROLES = frozenset({"operations_user", "system_owner", "audit_reviewer"})
OWNER_TARGET = dt.timedelta(minutes=5)  # exception.owner_assignment_target (proposed target)
MANUAL_SUPPORT_PREFIX = "Manual support request"
