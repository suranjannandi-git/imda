"""KycAgent: official-source identity check. Closed outcome vocabulary Approve / Resubmit / Pending.

The agent records an assistance result and routes work. It never writes Validated: `advances_gate` is always false and no
outcome (including Approve) clears the registration gate. Any source problem records no outcome and routes to a human.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.adapters.base import AdapterEvidence
from app.exceptions import InvalidTransitionError, NotFoundError, ValidationFailedError
from app.models import AgentAction, EvidenceReference, IntegrationWork, LifecycleGate
from app.repositories.b2_repository import KycRepository, TemplateRepository
from app.repositories.case_repository import CaseRepository
from app.repositories.registration_repository import RegistrationRepository
from app.repositories.work_repository import AgentActionRepository, WorkRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService
from app.services.case_lifecycle_service import CaseLifecycleService
from app.services.exception_service import ExceptionService
from app.services.gate_guard_service import HELD, RESUB, SUBMITTED, GateGuardService
from app.services.idempotency_service import IdempotencyService
from app.services.integration_work_service import IntegrationWorkService
from app.services.policy_service import PolicyService
from app.services.review_task_service import ReviewTaskService

OUTCOMES = ("Approve", "Resubmit", "Pending")
PURPOSE = "Official-source identity check for supplier registration"
SOURCE_NAME = "Official identity source"
FALLBACK_ACTION = "Record a disposition by the manual route; no official-source result was used"
RESUBMIT_TEMPLATE = "registration_correction_requested"
DEFAULT_SUPPLIER_TEXT = "Sign in, correct the flagged details and resubmit."


class KycAgent:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.cases = CaseRepository(db)
        self.reg = RegistrationRepository(db)
        self.kyc = KycRepository(db)
        self.templates = TemplateRepository(db)
        self.work_repo = WorkRepository(db)
        self.actions = AgentActionRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)
        self.idem = IdempotencyService(db)
        self.policy = PolicyService(db)
        self.guard = GateGuardService(db)
        self.lifecycle = CaseLifecycleService(db)
        self.work = IntegrationWorkService(db)
        self.review = ReviewTaskService(db)
        self.orchestrator = OrchestratorAgent(db)
        self.exceptions = ExceptionService(db)

    # ------------------------------------------------------------------ reads
    def list_checks(self, actor: CurrentUser, case_id: uuid.UUID, limit: int, offset: int) -> tuple[list[AgentAction], int]:
        self.authz.require_case_access(actor, case_id, "kyc.read")
        return self.kyc.list(case_id, limit, offset)

    def get_check(self, actor: CurrentUser, case_id: uuid.UUID, agent_action_id: uuid.UUID) -> AgentAction:
        self.authz.require_case_access(actor, case_id, "kyc.read")
        row = self.kyc.get(case_id, agent_action_id)
        if row is None:
            raise NotFoundError()
        return row

    # ------------------------------------------------------------------ request
    def request(self, actor: CurrentUser, case_id: uuid.UUID, key: str | None) -> tuple[IntegrationWork, bool]:
        """Queue an official_source_kyc_check. Returns (work, replayed). The adapter runs after commit (see work_runner)."""
        self.authz.require_case_access(actor, case_id, "kyc.request")
        idem = self.idem.begin("kyc_check_request", key, {"op": "kyc", "case": str(case_id)}, actor.user_id, case_id)
        if idem.replay:
            existing = self.work_repo.get(uuid.UUID(idem.result_reference or ""))
            if existing is None:
                raise NotFoundError()
            return existing, True
        gate = self.cases.get_gate(case_id)
        if gate is None:
            raise NotFoundError()
        if gate.gate_status not in (SUBMITTED, HELD):
            raise InvalidTransitionError(f"A KYC check cannot be requested while the registration gate is {gate.gate_status}")
        work = self.work.queue(case_id=case_id, boundary_type="official_sources", work_type="official_source_kyc_check",
                               initiating_component="kyc_agent", correlation_id=actor.correlation_id,
                               request_ref=f"kyc:{case_id}", is_idempotent=True)
        self._audit_action(case_id, None, "kyc.requested", actor.correlation_id, status="Queued", note=f"requested by {actor.login_name}")
        if self.policy.source_permissions_open():
            action = self._action(case_id, "Source Unavailable", None, "kyc.source_permissions is an open decision: no official source was queried",
                                  actor.correlation_id, confidence="Not Assessed", owner_role="compliance_risk_reviewer",
                                  intervention=FALLBACK_ACTION)
            work.agent_action_id = action.agent_action_id
            work.work_status = "Manual Fallback"
            work.manual_fallback_status = "Requested"
            work.failure_class = "policy_gate"
            work.outcome_summary = "No official source queried: source permissions are an open decision"
            self._route_failure(work, action, "Source Unavailable", actor.correlation_id)
        self.idem.complete(idem.record, 201, str(work.integration_work_id), work.integration_work_id)
        self.db.commit()
        return work, False

    # ------------------------------------------------------------------ adapter callbacks
    def build_request(self, work: IntegrationWork) -> dict[str, Any]:
        latest = self.reg.latest_submission(work.case_id)
        return {
            "operation": "kyc_check", "purpose": PURPOSE,
            "legal_entity_name": latest.legal_entity_name if latest else None,
            "tax_identifier": latest.tax_identifier if latest else None,
            "country_code": latest.country_code if latest else None,
        }

    def check(self, work: IntegrationWork, evidence: AdapterEvidence) -> None:
        """Record the check result (on_result callback). Only Approve, Resubmit or Pending can be an outcome."""
        case_id, corr = work.case_id, work.correlation_id
        if evidence.failure_class is not None:
            status = "Source Conflict" if evidence.failure_class == "conflict" else "Source Unavailable"
            action = self._action(case_id, status, None, f"{SOURCE_NAME}: {evidence.outcome_summary}", corr, confidence="Not Assessed",
                                  owner_role="compliance_risk_reviewer" if status == "Source Conflict" else "procurement_coordinator",
                                  intervention=FALLBACK_ACTION)
            work.agent_action_id = action.agent_action_id
            self._route_failure(work, action, status, corr)
            return
        payload = evidence.payload or {}
        outcome = payload.get("outcome")
        if payload.get("confidence") == "Low":
            action = self._action(case_id, "Low Confidence", None, f"{SOURCE_NAME} ({evidence.external_reference}): low-confidence match, no outcome recorded",
                                  corr, confidence="Low", owner_role="compliance_risk_reviewer", intervention=FALLBACK_ACTION)
            work.agent_action_id = action.agent_action_id
            self._route_failure(work, action, "Low Confidence", corr)
            return
        if outcome not in OUTCOMES:
            action = self._action(case_id, "Failed", None, f"{SOURCE_NAME}: result outside the allowed vocabulary, no outcome recorded", corr,
                                  confidence="Not Assessed", owner_role="compliance_risk_reviewer", intervention=FALLBACK_ACTION)
            work.agent_action_id = action.agent_action_id
            self._route_failure(work, action, "Failed", corr)
            return
        action = self._action(case_id, "Completed", str(outcome),
                              f"{SOURCE_NAME} ({evidence.external_reference}): {evidence.outcome_summary}", corr)
        work.agent_action_id = action.agent_action_id
        self.reg.add(EvidenceReference(
            case_id=case_id, agent_action_id=action.agent_action_id, evidence_type="official_source_result",
            source_reference=f"KYC official-source check {evidence.external_reference}"[:300], source_name=SOURCE_NAME,
            source_purpose=PURPOSE, observed_at=evidence.responded_at,
        ))
        self._audit_action(case_id, action, "kyc.outcome_recorded", corr, status=str(outcome), note=SOURCE_NAME)
        self.route_outcome(case_id, action, corr)

    # ------------------------------------------------------------------ routing
    def route_outcome(self, case_id: uuid.UUID, action: AgentAction, corr: str) -> None:
        """Pending -> compliance task + Validation Held; Resubmit -> supplier task + Resubmission Required; Approve -> nothing."""
        gate = self.cases.get_gate(case_id)
        if gate is None:
            raise NotFoundError()
        if action.outcome_status == "Pending":
            if self.review.open_count(case_id, review_type="compliance_risk_kyc_pending") == 0:
                task = self.orchestrator.route_task(
                    case_id=case_id, review_type="compliance_risk_kyc_pending", accountable_route="compliance_risk",
                    required_action_text="Review the Pending KYC result and record a disposition", correlation_id=corr,
                    agent_action_id=action.agent_action_id)
            else:
                task = None
            self._hold(gate, HELD, "kyc_pending", "Pending KYC: the KYC Agent recorded Pending; a Compliance/Risk task is open",
                       "Compliance/Risk reviewer records a disposition", "compliance_risk_reviewer",
                       task.owner_user_id if task else None, "compliance_risk: Compliance/Risk queue", corr)
        elif action.outcome_status == "Resubmit":
            if self.review.open_count(case_id, review_type="supplier_correction") == 0:
                template = self.templates.get(RESUBMIT_TEMPLATE)
                text = (template.requested_action_text if template and template.requested_action_text else DEFAULT_SUPPLIER_TEXT)
                self.orchestrator.route_task(
                    case_id=case_id, review_type="supplier_correction", accountable_route="supplier",
                    required_action_text="Supplier to correct the flagged details and resubmit", correlation_id=corr,
                    agent_action_id=action.agent_action_id, supplier_visible=True, supplier_safe_action_text=text)
            self._hold(gate, RESUB, "kyc_resubmit", "KYC Resubmit: the supplier is asked to correct the flagged details",
                       "Supplier corrects and resubmits", "supplier_user", None, None, corr)
        # Approve: an agent outcome only. No task, no hold change, no gate effect.

    def _route_failure(self, work: IntegrationWork, action: AgentAction, status: str, corr: str) -> None:
        case_id = work.case_id
        conflictish = status in ("Source Conflict", "Low Confidence")
        queue = "compliance_risk" if conflictish else "procurement_operations"
        exc_type = {"Source Conflict": "conflict", "Low Confidence": "agent_low_confidence", "Failed": "agent_exception"}.get(
            status, "timeout" if "timeout" in (work.outcome_summary or action.explanation_reference).lower() else "unavailable")
        failure = {"Source Conflict": "conflict", "Low Confidence": "validation", "Failed": "internal"}.get(
            status, work.failure_class or "dependency")
        exc = self.exceptions.raise_exception(
            case_id=case_id, exception_type=exc_type, failure_class=failure, accountable_queue=queue,
            reconciliation_path="Accountable reviewer records a disposition by the manual route",
            correlation_id=corr, boundary_type="official_sources", integration_work_id=work.integration_work_id,
            agent_action_id=action.agent_action_id)
        task = self.orchestrator.route_task(
            case_id=case_id, review_type="source_fallback", accountable_route=queue,
            required_action_text="Record a disposition by the manual route; no automated KYC outcome exists",
            correlation_id=corr, agent_action_id=action.agent_action_id, exception_id=exc.exception_id)
        self._audit_action(case_id, action, "kyc.source_failed", corr, status=status, note=SOURCE_NAME)
        reason = {"Source Conflict": "source_conflict", "Low Confidence": "compliance_risk_open"}.get(status, "source_unavailable")
        gate = self.cases.get_gate(case_id)
        if gate is not None:
            self._hold(gate, HELD, reason, f"KYC check did not produce an outcome ({status})", "Accountable reviewer records a disposition",
                       "compliance_risk_reviewer" if conflictish else "procurement_coordinator",
                       task.owner_user_id or exc.reconciliation_owner_user_id, f"{queue}: {exc.reconciliation_path}", corr)

    def _hold(self, gate: LifecycleGate, target: str, reason: str, explanation: str, next_action: str, owner_role: str,
              owner_user_id: uuid.UUID | None, route: str | None, corr: str) -> None:
        prior = gate.gate_status
        movable = prior == SUBMITTED or (target == RESUB and prior == HELD)
        if not movable:
            return  # an existing hold keeps its reason; Draft/Validated/Resubmission Required are not changed by an agent
        self.guard.move(gate, target, hold_reason=reason, explanation=explanation)
        self.lifecycle.set_hold(gate.case_id, reason, explanation, next_action, owner_role, owner_user_id, route)
        self.audit.record(AuditEventIn(
            case_id=gate.case_id, event_type="registration.held" if target == HELD else "registration.resubmission_required",
            entity_type="lifecycle_gate", entity_id=str(gate.gate_id), actor_type="system", outcome_class="system_event",
            prior_status=prior, resulting_status=gate.gate_status, reason_reference=reason, correlation_id=corr))

    # ------------------------------------------------------------------ override (new row, never an edit)
    def override(self, actor: CurrentUser, case_id: uuid.UUID, prior_action_id: uuid.UUID, outcome: str, reason: str) -> AgentAction:
        """An accountable reviewer replaces a KYC result: the prior row is untouched and a new row links back to it."""
        self.authz.require_case_access(actor, case_id, "kyc.override")
        if outcome not in OUTCOMES:
            raise ValidationFailedError("outcome must be Approve, Resubmit or Pending")
        if not reason.strip():
            raise ValidationFailedError("An override needs a reason")
        prior = self.kyc.get(case_id, prior_action_id)
        if prior is None:
            raise NotFoundError()
        row = self._action(case_id, "Completed", outcome, f"Override of {prior.agent_action_id} recorded by {actor.login_name}", actor.correlation_id,
                           override_of=prior.agent_action_id)
        row.intervention_disposition = reason.strip()[:300]
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type="kyc.override_recorded", entity_type="agent_action", entity_id=str(row.agent_action_id),
            actor_type="user", actor_user_id=actor.user_id, outcome_class="accountable_human_outcome",
            purpose=PURPOSE, prior_status=prior.outcome_status or prior.action_status, resulting_status=outcome,
            accountable_outcome=f"Override recorded: {outcome}"[:200], override_or_escalation=f"override of {prior.agent_action_id}",
            reason_reference=reason.strip()[:300], correlation_id=actor.correlation_id))
        self.route_outcome(case_id, row, actor.correlation_id)
        self.db.commit()
        return row

    # ------------------------------------------------------------------ helpers
    def _action(self, case_id: uuid.UUID, status: str, outcome: str | None, explanation: str, corr: str, *, confidence: str | None = None,
                owner_role: str | None = None, intervention: str | None = None, override_of: uuid.UUID | None = None) -> AgentAction:
        return self.actions.add(AgentAction(
            case_id=case_id, agent_type="kyc", action_type="official_source_check", output_class="check", action_status=status,
            outcome_status=outcome, explanation_reference=explanation[:300], confidence_flag=confidence, advances_gate=False,
            intervention_owner_role=owner_role, intervention_action=intervention, override_of_agent_action_id=override_of,
            correlation_id=corr))

    def _audit_action(self, case_id: uuid.UUID, action: AgentAction | None, event: str, corr: str, *, status: str, note: str) -> None:
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type=event, entity_type="agent_action" if action else "integration_work",
            entity_id=str(action.agent_action_id) if action else None, actor_type="agent", agent_type="kyc",
            outcome_class="agent_assistance", source_reference=SOURCE_NAME, purpose=PURPOSE, resulting_status=status,
            reason_reference=note[:300], correlation_id=corr))
