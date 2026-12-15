"""SupplierStatusService: template-only supplier text. Never exposes internal fields and never states an approval."""

from __future__ import annotations

import re
import uuid

from sqlalchemy.orm import Session

from app.exceptions import ValidationFailedError
from app.models import SupplierMessageTemplate
from app.repositories.b2_repository import TemplateRepository
from app.repositories.task_repository import TaskRepository
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b2_schemas import SupplierStatus
from app.services.authorization_service import AuthorizationService
from app.services.case_lifecycle_service import CaseLifecycleService
from app.services.gate_guard_service import GateGuardService
from app.services.review_task_service import ReviewTaskService

DEFERRED_TEXT = "Later stages are Deferred, not implemented."
DEFAULT_TEMPLATE = "registration_received"
CORRECTION_TEMPLATE = "registration_correction_requested"
MANUAL_SUPPORT_TEMPLATE = "registration_manual_support"
GENERIC_HOLD_TEMPLATE = "registration_in_progress"

# Hold reasons that have their own template are found by hold_reason_code; the rest use the generic in-progress text.
FALLBACK_BY_HOLD = {
    "duplicate_block": GENERIC_HOLD_TEMPLATE, "tax_conflict": GENERIC_HOLD_TEMPLATE, "bank_discrepancy": GENERIC_HOLD_TEMPLATE,
    "source_conflict": "registration_source_delay", "integration_uncertainty": "registration_source_delay",
    "finance_tax_open": GENERIC_HOLD_TEMPLATE, "compliance_risk_open": "registration_under_review",
}

_FORBIDDEN = re.compile(
    r"\b(approved?|approval|validated|onboarded|accepted|cleared|kyc|score|scores|risk|compliance|itsm|ticket|exception|"
    r"internal|queue|reviewer|agent|mdg|conflict|duplicate|blocked|failed|discrepancy|hr|doa|legal|commercial|personnel)\b",
    re.IGNORECASE,
)
_ALLOWED_PHRASE = re.compile(r"\bnot an approval\b", re.IGNORECASE)


def wording_violations(text: str) -> list[str]:
    """Words that would reveal internal state or imply approval. 'not an approval' is the one permitted phrase."""
    return sorted({m.group(0).lower() for m in _FORBIDDEN.finditer(_ALLOWED_PHRASE.sub("", text))})


def assert_template_safe(template: SupplierMessageTemplate) -> None:
    """Fail closed: a template with internal detail, approval flags or forbidden wording is never shown."""
    if template.contains_internal_detail or template.represents_approval:
        raise ValidationFailedError("Supplier text is not available")
    found = wording_violations(" ".join(filter(None, (template.subject_text, template.body_text, template.requested_action_text))))
    if found:
        raise ValidationFailedError("Supplier text is not available")


class SupplierStatusService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.templates = TemplateRepository(db)
        self.tasks = TaskRepository(db)
        self.authz = AuthorizationService(db)
        self.cases = CaseLifecycleService(db)
        self.guard = GateGuardService(db)

    def _template(self, hold_code: str | None) -> SupplierMessageTemplate:
        row = None
        if hold_code:
            row = self.templates.by_hold(hold_code) or self.templates.get(FALLBACK_BY_HOLD.get(hold_code, GENERIC_HOLD_TEMPLATE))
        row = row or self.templates.get(DEFAULT_TEMPLATE)
        if row is None:
            raise ValidationFailedError("Supplier text is not available")
        assert_template_safe(row)
        return row

    def status(self, actor: CurrentUser, case_id: uuid.UUID) -> SupplierStatus:
        scope = self.authz.require_case_access(actor, case_id, "supplier_status.read")
        case = scope.case
        gate = self.cases.repo.get_gate(case_id)
        hold = (gate.hold_reason_code if gate is not None else None) or case.hold_reason_code
        status_template = self._template(hold)
        visible = ReviewTaskService.supplier_projection(self.tasks.for_case(case_id))
        open_visible = [t for t in visible if t.task_status in ("Open", "In Progress") and t.supplier_safe_action_text]
        action_text = open_visible[0].supplier_safe_action_text if open_visible else status_template.requested_action_text
        explanation: str | None = None
        if hold == "kyc_resubmit" or any(t.review_type == "supplier_correction" for t in open_visible):
            correction = self.templates.get(CORRECTION_TEMPLATE)
            if correction is not None:
                assert_template_safe(correction)
                explanation = correction.body_text
        support = self.templates.get(MANUAL_SUPPORT_TEMPLATE)
        return SupplierStatus(
            case_id=case.case_id, case_reference=case.case_reference, stage="Registration",
            registration_status_text=status_template.body_text, requested_action_text=action_text,
            resubmission_explanation=explanation, proposals_awaiting_confirmation=self.guard.unconfirmed_proposals(case_id),
            manual_support_available=support is not None, deferred_stages_text=DEFERRED_TEXT, updated_at=case.updated_at,
        )
