"""GateGuardService: Registration gate transition table, Validated guards and hold-reason selection."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.exceptions import InvalidTransitionError
from app.models import LifecycleGate
from app.repositories.case_repository import CaseRepository
from app.repositories.registration_repository import RegistrationRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.work_repository import WorkRepository

SUBMITTED, HELD, VALIDATED, RESUB, DRAFT = "Submitted", "Validation Held", "Validated", "Resubmission Required", "Draft"

# from -> allowed targets. Validated is reachable only through RegistrationService.record_validated.
TRANSITIONS: dict[str, frozenset[str]] = {
    DRAFT: frozenset({SUBMITTED}),
    SUBMITTED: frozenset({HELD, RESUB, VALIDATED}),
    HELD: frozenset({SUBMITTED, RESUB, VALIDATED}),
    RESUB: frozenset({SUBMITTED}),
    VALIDATED: frozenset(),
}

# Closed vocabulary order used by next_hold_reason.
HOLD_ORDER = (
    "duplicate_block", "identity_conflict", "tax_conflict", "bank_discrepancy", "missing_evidence",
    "unconfirmed_proposals", "kyc_pending", "kyc_resubmit", "source_unavailable", "source_conflict",
    "integration_uncertainty", "finance_tax_open", "compliance_risk_open",
)

G_OUTCOME = "validation_outcome_on_record"
G_FINANCE = "no_open_finance_tax_task"
G_COMPLIANCE = "no_open_compliance_risk_task"
G_FIELD = "required_field_not_confirmed"


class GateGuardService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.cases = CaseRepository(db)
        self.reg = RegistrationRepository(db)
        self.tasks = TaskRepository(db)
        self.work = WorkRepository(db)

    @staticmethod
    def can_transition(current: str, target: str) -> bool:
        return target in TRANSITIONS.get(current, frozenset())

    def require_transition(self, gate: LifecycleGate, target: str) -> None:
        if not self.can_transition(gate.gate_status, target):
            raise InvalidTransitionError(f"Registration gate cannot move from {gate.gate_status} to {target}")

    def move(self, gate: LifecycleGate, target: str, *, hold_reason: str | None = None, explanation: str | None = None) -> str:
        """Apply a non-Validated transition. Returns the prior status. The caller audits and commits."""
        if target == VALIDATED:
            raise InvalidTransitionError("Validated is recorded only by an accountable human")
        self.require_transition(gate, target)
        prior = gate.gate_status
        gate.gate_status = target
        if target in (HELD, RESUB):
            gate.hold_reason_code = hold_reason
            gate.hold_explanation = explanation[:500] if explanation else None
        else:
            gate.hold_reason_code = None
            gate.hold_explanation = None
        self.db.flush()
        return prior

    def update_hold(self, gate: LifecycleGate, hold_reason: str, explanation: str) -> None:
        """Change the reason while already held (Validation Held to Validation Held)."""
        gate.hold_reason_code = hold_reason
        gate.hold_explanation = explanation[:500]
        self.db.flush()

    # ------------------------------------------------------------------ field satisfaction
    def field_satisfaction(self, case_id: uuid.UUID) -> dict[str, bool]:
        """Required field key -> satisfied. Only the current item of a field counts, and it must satisfy."""
        current: dict[str, bool] = {}
        for item in self.reg.current_items(case_id):  # ordered by capture time; latest wins
            current[item.field_key] = item.satisfies_required_field
        return {d.field_key: current.get(d.field_key, False) for d in self.reg.field_definitions() if d.is_required}

    def unconfirmed_proposals(self, case_id: uuid.UUID) -> int:
        return sum(1 for i in self.reg.current_items(case_id) if i.information_state == "proposed")

    # ------------------------------------------------------------------ guards
    def evaluate_validated_guards(self, case_id: uuid.UUID, authoritative_reference: str | None) -> list[str]:
        """Names of every unmet guard (empty list means Validated may be recorded)."""
        unmet: list[str] = []
        mdg = self.work.latest_for_case(case_id, "mdg_validation_request")
        sll = self.work.latest_for_case(case_id, "supplier_lifecycle_sync")
        if not authoritative_reference or mdg is None or mdg.work_status != "Succeeded" or sll is None or sll.work_status != "Succeeded":
            unmet.append(G_OUTCOME)
        if self.tasks.open_count(case_id, review_type="finance_tax_validation") > 0:
            unmet.append(G_FINANCE)
        if self.tasks.open_count(case_id, route="compliance_risk") > 0:
            unmet.append(G_COMPLIANCE)
        unmet.extend(f"{G_FIELD}:{key}" for key, ok in self.field_satisfaction(case_id).items() if not ok)
        return unmet

    def next_hold_reason(self, case_id: uuid.UUID, signals: frozenset[str] = frozenset()) -> str | None:
        """First applicable code from the closed vocabulary: explicit signals first, then state derived from records."""
        derived: set[str] = set(signals)
        if self.tasks.open_count(case_id, review_type="finance_tax_validation") > 0:
            derived.add("finance_tax_open")
        if self.tasks.open_count(case_id, review_type="compliance_risk_kyc_pending") > 0:
            derived.add("kyc_pending")
        elif self.tasks.open_count(case_id, route="compliance_risk") > 0:
            derived.add("compliance_risk_open")
        if self.unconfirmed_proposals(case_id) > 0:
            derived.add("unconfirmed_proposals")
        if not any(i.evidence_type == "uploaded_document" for i in self.reg.list_evidence(case_id, "uploaded_document", False, 1, 0)[0]):
            derived.add("missing_evidence")
        return next((code for code in HOLD_ORDER if code in derived), None)
