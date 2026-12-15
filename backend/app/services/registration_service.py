"""RegistrationService: submit, resubmit, request_validation, request_correction and record_validated.

record_validated is the ONLY writer of gate_status = Validated. Work results (MDG, Supplier Lifecycle) are
applied to the gate here as holds, never as Validated.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.adapters.base import AdapterEvidence
from app.clock import utcnow
from app.exceptions import (
    GuardFailedError,
    InvalidTransitionError,
    NotFoundError,
    ValidationFailedError,
)
from app.models import EvidenceReference, InformationItem, IntegrationWork, LifecycleGate, RegistrationSubmission, ReviewTask
from app.repositories.case_repository import CaseRepository
from app.repositories.policy_repository import PolicyRepository
from app.repositories.registration_repository import RegistrationRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.work_repository import WorkRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.schemas.registration_schemas import (
    CorrectionRequestCreate,
    RegistrationResubmissionCreate,
    RegistrationSubmissionCreate,
    RegistrationValidatedRecord,
)
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService
from app.services.case_lifecycle_service import CaseLifecycleService
from app.services.exception_codes import CONFLICT_ROUTES
from app.services.exception_service import ExceptionService
from app.services.gate_guard_service import HELD, RESUB, SUBMITTED, VALIDATED, GateGuardService
from app.services.idempotency_service import IdempotencyService
from app.services.integration_work_service import IntegrationWorkService
from app.services.review_task_service import ReviewTaskService

INTERNAL_TERMS = ("internal", "personnel", "legal", "commercial", "deliberat", "risk score", "investigat")
IDENTIFIER_FIELDS = ("legal_entity_name", "tax_identifier", "country_code")
TECHNICAL_HOLDS = ("source_unavailable", "integration_uncertainty")


class RegistrationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.cases = CaseRepository(db)
        self.reg = RegistrationRepository(db)
        self.tasks = TaskRepository(db)
        self.work_repo = WorkRepository(db)
        self.policy = PolicyRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)
        self.idem = IdempotencyService(db)
        self.guard = GateGuardService(db)
        self.lifecycle = CaseLifecycleService(db)
        self.work = IntegrationWorkService(db)
        self.review = ReviewTaskService(db)
        self.orchestrator = OrchestratorAgent(db)
        self.exceptions = ExceptionService(db)

    # ------------------------------------------------------------------ helpers
    def _gate(self, case_id: uuid.UUID) -> LifecycleGate:
        gate = self.cases.get_gate(case_id)
        if gate is None:
            raise NotFoundError()
        return gate

    def _gate_audit(self, gate: LifecycleGate, event: str, prior: str | None, actor: CurrentUser | None, correlation_id: str,
                    outcome_class: str = "system_event", reason: str | None = None) -> None:
        self.audit.record(AuditEventIn(
            case_id=gate.case_id, event_type=event, entity_type="lifecycle_gate", entity_id=str(gate.gate_id),
            actor_type="user" if actor else "system", actor_user_id=actor.user_id if actor else None,
            outcome_class=outcome_class,
            prior_status=prior, resulting_status=gate.gate_status, reason_reference=reason, correlation_id=correlation_id,
        ))

    def _new_submission(self, actor: CurrentUser, case_id: uuid.UUID, body: RegistrationSubmissionCreate, kind: str,
                        reason_code: str | None) -> RegistrationSubmission:
        country = body.country_code.strip().upper()
        if len(country) != 2 or not country.isalpha():
            raise ValidationFailedError("country_code must be two letters")
        prior = self.reg.latest_submission(case_id)
        submission = RegistrationSubmission(
            case_id=case_id, sequence_number=(prior.sequence_number + 1) if prior else 1, submission_kind=kind,
            submitted_by_user_id=actor.user_id, prior_submission_id=prior.submission_id if prior else None,
            legal_entity_name=body.legal_entity_name.strip(), tax_identifier=body.tax_identifier.strip(), country_code=country,
            correction_reason_code=reason_code, correlation_id=actor.correlation_id, submitted_at=utcnow(),
        )
        self.reg.add(submission)
        current = {i.field_key: i for i in self.reg.current_items(case_id)}
        values = {"legal_entity_name": submission.legal_entity_name, "tax_identifier": submission.tax_identifier, "country_code": country}
        for key in IDENTIFIER_FIELDS:
            field = self.reg.get_field(key)
            prev = current.get(key)
            self.reg.add(InformationItem(
                case_id=case_id, field_key=key, information_state="supplier_submitted", value_text=values[key],
                source_type="supplier_entry", source_reference=f"registration submission {submission.sequence_number}",
                classification=field.classification if field else "Confidential",
                supersedes_information_id=prev.information_id if prev else None, submission_id=submission.submission_id,
                actor_user_id=actor.user_id, correlation_id=actor.correlation_id, captured_at=utcnow(),
            ))
        return submission

    def _result(self, case_id: uuid.UUID, submission: RegistrationSubmission) -> tuple[RegistrationSubmission, LifecycleGate, list[IntegrationWork]]:
        return submission, self._gate(case_id), self.work_repo.for_submission(case_id, str(submission.submission_id))

    # ------------------------------------------------------------------ supplier actions
    def submit(self, actor: CurrentUser, case_id: uuid.UUID, body: RegistrationSubmissionCreate, key: str | None
               ) -> tuple[RegistrationSubmission, LifecycleGate, list[IntegrationWork], bool]:
        self.authz.require_case_access(actor, case_id, "registration.submit")
        idem = self.idem.begin("registration_submit", key, {"op": "submit", "case": str(case_id), **body.model_dump()}, actor.user_id, case_id)
        if idem.replay:
            existing = self.reg.get_submission(uuid.UUID(idem.result_reference or ""))
            if existing is None:
                raise NotFoundError()
            return (*self._result(case_id, existing), True)
        gate = self._gate(case_id)
        if gate.gate_status != "Draft":
            raise InvalidTransitionError("The initial submission has already been made; use a resubmission")
        submission = self._new_submission(actor, case_id, body, "initial", None)
        prior = self.guard.move(gate, SUBMITTED)
        ref = str(submission.submission_id)
        for boundary, work_type in (("supplier_lifecycle", "supplier_lifecycle_sync"), ("mdg_vendor_master", "mdg_validation_request")):
            self.work.queue(case_id=case_id, boundary_type=boundary, work_type=work_type, initiating_component="case_lifecycle",
                            correlation_id=actor.correlation_id, request_ref=ref)
        self.lifecycle.clear_hold(case_id, "Supplier to confirm proposed values", "supplier_user")
        self._gate_audit(gate, "registration.submitted", prior, actor, actor.correlation_id, reason=f"submission {submission.sequence_number}")
        self.idem.complete(idem.record, 201, ref)
        self.db.commit()
        return (*self._result(case_id, submission), False)

    def resubmit(self, actor: CurrentUser, case_id: uuid.UUID, body: RegistrationResubmissionCreate, key: str | None
                 ) -> tuple[RegistrationSubmission, LifecycleGate, list[IntegrationWork], bool]:
        self.authz.require_case_access(actor, case_id, "registration.submit")
        idem = self.idem.begin("registration_resubmit", key, {"op": "resubmit", "case": str(case_id), **body.model_dump()}, actor.user_id, case_id)
        if idem.replay:
            existing = self.reg.get_submission(uuid.UUID(idem.result_reference or ""))
            if existing is None:
                raise NotFoundError()
            return (*self._result(case_id, existing), True)
        gate = self._gate(case_id)
        if gate.gate_status not in (RESUB, HELD):
            raise InvalidTransitionError(f"A resubmission is not allowed while the gate is {gate.gate_status}")
        submission = self._new_submission(actor, case_id, body, body.submission_kind, body.correction_reason_code)
        prior = self.guard.move(gate, SUBMITTED)
        for task in self.tasks.for_case(case_id):
            if task.review_type == "supplier_correction" and task.task_status in ("Open", "In Progress"):
                task.task_status = "Cancelled"
        self.work.queue(case_id=case_id, boundary_type="mdg_vendor_master", work_type="mdg_validation_request",
                        initiating_component="case_lifecycle", correlation_id=actor.correlation_id, request_ref=str(submission.submission_id))
        self.lifecycle.clear_hold(case_id, "Supplier to confirm submitted values", "supplier_user")
        self._gate_audit(gate, "registration.resubmitted", prior, actor, actor.correlation_id, reason=body.submission_kind)
        self.idem.complete(idem.record, 201, str(submission.submission_id))
        self.db.commit()
        return (*self._result(case_id, submission), False)

    def list_submissions(self, actor: CurrentUser, case_id: uuid.UUID, limit: int, offset: int) -> tuple[list[RegistrationSubmission], int]:
        self.authz.require_case_access(actor, case_id, "registration.read")
        return self.reg.list_submissions(case_id, limit, offset)

    # ------------------------------------------------------------------ staff actions
    def request_validation(self, actor: CurrentUser, case_id: uuid.UUID, key: str | None) -> tuple[IntegrationWork, bool]:
        self.authz.require_case_access(actor, case_id, "registration.validation_request")
        idem = self.idem.begin("validation_request", key, {"op": "validation", "case": str(case_id)}, actor.user_id, case_id)
        if idem.replay:
            work = self.work_repo.get(uuid.UUID(idem.result_reference or ""))
            if work is None:
                raise NotFoundError()
            return work, True
        gate = self._gate(case_id)
        latest = self.reg.latest_submission(case_id)
        if gate.gate_status not in (SUBMITTED, HELD) or latest is None:
            raise InvalidTransitionError("Validation can be requested only for a submitted registration")
        work = self.work.queue(case_id=case_id, boundary_type="mdg_vendor_master", work_type="mdg_validation_request",
                               initiating_component="case_lifecycle", correlation_id=actor.correlation_id,
                               request_ref=str(latest.submission_id))
        self._gate_audit(gate, "registration.validation_requested", gate.gate_status, actor, actor.correlation_id)
        self.idem.complete(idem.record, 201, str(work.integration_work_id), work.integration_work_id)
        self.db.commit()
        return work, False

    def request_correction(self, actor: CurrentUser, case_id: uuid.UUID, body: CorrectionRequestCreate) -> ReviewTask:
        self.authz.require_case_access(actor, case_id, "registration.correction_request")
        gate = self._gate(case_id)
        self.guard.require_transition(gate, RESUB)
        text = body.supplier_safe_action_text
        if body.template_key:
            template = self.policy.get_template(body.template_key)
            if template is None:
                raise ValidationFailedError("Unknown template_key")
            text = template.requested_action_text or template.body_text
        lowered = text.lower()
        if any(term in lowered for term in INTERNAL_TERMS):
            raise ValidationFailedError("supplier_safe_action_text must not contain internal detail")
        prior = self.guard.move(gate, RESUB, hold_reason=body.hold_reason_code, explanation=body.required_action_text)
        self.lifecycle.set_hold(case_id, body.hold_reason_code, body.required_action_text, text, "supplier_user")
        task = self.review.create(
            case_id=case_id, review_type="supplier_correction", accountable_route="supplier",
            required_action_text=body.required_action_text, correlation_id=actor.correlation_id,
            supplier_visible=True, supplier_safe_action_text=text, actor_user_id=actor.user_id,
        )
        self._gate_audit(gate, "registration.correction_requested", prior, actor, actor.correlation_id,
                         outcome_class="accountable_human_outcome", reason=body.hold_reason_code)
        self.db.commit()
        return task

    def record_validated(self, actor: CurrentUser, case_id: uuid.UUID, body: RegistrationValidatedRecord) -> LifecycleGate:
        """The only path to Validated: a named human, every guard met, one transaction."""
        self.authz.require_case_access(actor, case_id, "registration.record_validated")
        gate = self._gate(case_id)
        if gate.gate_status == VALIDATED:
            return gate
        self.guard.require_transition(gate, VALIDATED)
        unmet = self.guard.evaluate_validated_guards(case_id, body.authoritative_reference)
        if unmet:
            self.db.rollback()
            raise GuardFailedError(unmet)
        prior = gate.gate_status
        gate.gate_status = VALIDATED
        gate.authoritative_reference = body.authoritative_reference
        gate.hold_reason_code = None
        gate.hold_explanation = None
        gate.outcome_recorded_by_type = body.outcome_source
        gate.decided_by_user_id = actor.user_id
        gate.decided_at = utcnow()
        self.lifecycle.clear_hold(case_id, "Registration validated; later stages are deferred, not implemented", None)
        self._gate_audit(gate, "registration.validated", prior, actor, actor.correlation_id,
                         outcome_class="accountable_human_outcome", reason=(body.note or body.authoritative_reference)[:300])
        self.db.commit()
        return gate

    # ------------------------------------------------------------------ work execution (adapter side effects)
    def build_request(self, work: IntegrationWork) -> dict[str, Any]:
        latest = self.reg.latest_submission(work.case_id)
        corr = self.cases.get_correlation(work.case_id)
        return {
            "operation": work.work_type,
            "supplier_reference": corr.supplier_reference if corr else None,
            "legal_entity_name": latest.legal_entity_name if latest else None,
            "tax_identifier": latest.tax_identifier if latest else None,
            "country_code": latest.country_code if latest else None,
        }

    def apply_result(self, work: IntegrationWork, evidence: AdapterEvidence) -> None:
        """Gate effect of a finished Supplier Lifecycle or MDG request. Never writes Validated."""
        corr = self.cases.get_correlation(work.case_id)
        gate = self._gate(work.case_id)
        if evidence.failure_class is None:
            if corr is not None:
                if work.work_type == "supplier_lifecycle_sync":
                    corr.supplier_lifecycle_reference = evidence.external_reference
                else:
                    corr.master_data_reference = evidence.external_reference
                    self._record_mdg_evidence(work, evidence, gate)
                if corr.supplier_lifecycle_reference and corr.master_data_reference:
                    corr.correlation_status = "Matched"
                corr.observed_at = utcnow()
            self._release_technical_hold(gate)
            return
        if gate.gate_status not in (SUBMITTED, HELD):
            return
        if evidence.failure_class == "conflict":
            conflict = str((evidence.payload or {}).get("conflict", "source_conflict"))
            reason = conflict if conflict in CONFLICT_ROUTES else "source_conflict"
            self._hold_for_conflict(work, gate, reason, evidence)
        else:
            self._hold_for_unavailable(work, gate, evidence)

    def _record_mdg_evidence(self, work: IntegrationWork, evidence: AdapterEvidence, gate: LifecycleGate) -> None:
        payload = evidence.payload or {}
        for label, value in (("Duplicate and block check", payload.get("duplicate")), ("Tax identifier validation", payload.get("tax"))):
            if value:
                self.reg.add(EvidenceReference(
                    case_id=work.case_id, gate_id=gate.gate_id, evidence_type="mdg_validation_result",
                    source_reference=f"MDG {evidence.external_reference}: {label}: {value}"[:300], source_name="MDG",
                    classification="Confidential", observed_at=evidence.responded_at,
                ))

    def _release_technical_hold(self, gate: LifecycleGate) -> None:
        if gate.gate_status == HELD and gate.hold_reason_code in TECHNICAL_HOLDS and self.tasks.open_count(gate.case_id) == 0:
            prior = self.guard.move(gate, SUBMITTED)
            self.lifecycle.clear_hold(gate.case_id, "Supplier to confirm submitted values", "supplier_user")
            self._gate_audit(gate, "registration.hold_released", prior, None, get_corr(gate))

    def _hold(self, gate: LifecycleGate, reason: str, explanation: str, next_action: str, owner_role: str) -> None:
        if gate.gate_status == HELD:
            self.guard.update_hold(gate, reason, explanation)
            prior = HELD
        else:
            prior = self.guard.move(gate, HELD, hold_reason=reason, explanation=explanation)
        self.lifecycle.set_hold(gate.case_id, reason, explanation, next_action, owner_role)
        self._gate_audit(gate, "registration.held", prior, None, get_corr(gate), reason=reason)

    def _hold_for_conflict(self, work: IntegrationWork, gate: LifecycleGate, reason: str, evidence: AdapterEvidence) -> None:
        queue, review_type, route, action = CONFLICT_ROUTES[reason]
        explanation = f"{evidence.outcome_summary} ({work.boundary_type})"
        exc = self.exceptions.raise_exception(
            case_id=work.case_id, exception_type="conflict", failure_class="conflict", accountable_queue=queue,
            reconciliation_path=f"{route} reviewer records a disposition on {reason.replace('_', ' ')}",
            correlation_id=work.correlation_id, boundary_type=work.boundary_type, integration_work_id=work.integration_work_id,
            disputed_facts_reference=f"{work.work_type}:{evidence.external_reference or 'none'}",
        )
        self.orchestrator.route_task(case_id=work.case_id, review_type=review_type, accountable_route=route, required_action_text=action,
                           correlation_id=work.correlation_id, exception_id=exc.exception_id)
        self._hold(gate, reason, explanation, action, "finance_tax_reviewer" if route == "finance_tax" else "procurement_coordinator")
        self.lifecycle.set_hold(work.case_id, reason, explanation, action,
                                "finance_tax_reviewer" if route == "finance_tax" else "procurement_coordinator",
                                exc.reconciliation_owner_user_id, f"{queue}: {exc.reconciliation_path}")

    def _hold_for_unavailable(self, work: IntegrationWork, gate: LifecycleGate, evidence: AdapterEvidence) -> None:
        timeout = "timeout" in evidence.outcome_summary.lower()
        uncertain = work.work_status == "Needs Reconciliation"
        exc = self.exceptions.raise_exception(
            case_id=work.case_id, exception_type="ambiguous_non_idempotent" if uncertain else ("timeout" if timeout else "unavailable"),
            failure_class=work.failure_class or "dependency", accountable_queue="procurement_operations",
            reconciliation_path="Procurement operations re-requests validation or reconciles with the retained system",
            correlation_id=work.correlation_id, boundary_type=work.boundary_type, integration_work_id=work.integration_work_id,
        )
        reason = "integration_uncertainty" if uncertain else "source_unavailable"
        action = "Procurement operations re-requests the validation"
        self._hold(gate, reason, f"{work.work_type} did not complete: {evidence.outcome_summary}", action, "procurement_coordinator")
        self.lifecycle.set_hold(work.case_id, reason, f"{work.work_type} did not complete", action, "procurement_coordinator",
                                exc.reconciliation_owner_user_id, f"procurement_operations: {exc.reconciliation_path}")


def get_corr(gate: LifecycleGate) -> str:
    from app.context import get_correlation_id

    return get_correlation_id()
