"""PrefillAgent: proposes values from an uploaded document. Proposals only; advances_gate is always false."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.adapters.base import AdapterEvidence
from app.exceptions import NotFoundError, ValidationFailedError
from app.models import AgentAction, EvidenceReference, IntegrationWork
from app.repositories.case_repository import CaseRepository
from app.repositories.registration_repository import RegistrationRepository
from app.repositories.work_repository import AgentActionRepository, WorkRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService
from app.services.exception_codes import CONFLICT_ROUTES  # noqa: F401  (routing vocabulary shared with registration)
from app.services.exception_service import ExceptionService
from app.services.information_service import InformationService
from app.services.integration_work_service import IntegrationWorkService
from app.services.policy_service import PolicyService
from app.services.review_task_service import ReviewTaskService

PURPOSE = "Pre-fill proposal for supplier registration"


class PrefillAgent:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.cases = CaseRepository(db)
        self.reg = RegistrationRepository(db)
        self.work_repo = WorkRepository(db)
        self.actions = AgentActionRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)
        self.policy = PolicyService(db)
        self.work = IntegrationWorkService(db)
        self.review = ReviewTaskService(db)
        self.orchestrator = OrchestratorAgent(db)
        self.exceptions = ExceptionService(db)
        self.info = InformationService(db)

    def _action(self, case_id: uuid.UUID, status: str, explanation: str, correlation_id: str, confidence: str | None = None) -> AgentAction:
        failed = status != "Completed"
        return self.actions.add(AgentAction(
            case_id=case_id, agent_type="prefill", action_type="prefill_proposal", output_class="proposal", action_status=status,
            explanation_reference=explanation[:300], confidence_flag=confidence, advances_gate=False,
            intervention_owner_role="procurement_coordinator" if failed else None,
            intervention_action="Collect the values from the supplier by the manual route" if failed else None,
            correlation_id=correlation_id,
        ))

    def _fallback_task(self, case_id: uuid.UUID, action: AgentAction, exception_id: uuid.UUID | None, correlation_id: str) -> None:
        self.orchestrator.route_task(
            case_id=case_id, review_type="source_fallback", accountable_route="procurement_operations",
            required_action_text="Collect the registration values by the manual route; no official source was used",
            correlation_id=correlation_id, agent_action_id=action.agent_action_id, exception_id=exception_id,
        )

    def request_prefill(self, actor: CurrentUser, case_id: uuid.UUID, evidence_id: uuid.UUID) -> tuple[IntegrationWork, bool]:
        """Returns (work, already_active). The adapter runs after commit (see work_runner)."""
        self.authz.require_case_access(actor, case_id, "prefill.request")
        evidence = self.reg.get_evidence(case_id, evidence_id)
        if evidence is None:
            raise NotFoundError("Evidence not found")
        if evidence.evidence_type != "uploaded_document":
            raise ValidationFailedError("Pre-fill reads uploaded documents only")
        ref = f"evidence:{evidence_id}"
        active = self.work_repo.active_prefill(case_id, ref)
        if active is not None:
            return active, True
        work = self.work.queue(case_id=case_id, boundary_type="official_sources", work_type="official_source_prefill",
                               initiating_component="prefill_agent", correlation_id=actor.correlation_id, request_ref=ref)
        if self.policy.source_permissions_open():
            action = self._action(case_id, "Source Unavailable", "kyc.source_permissions is an open decision: no official source was queried",
                                  actor.correlation_id, "Not Assessed")
            work.agent_action_id = action.agent_action_id
            work.work_status = "Manual Fallback"
            work.manual_fallback_status = "Requested"
            work.outcome_summary = "No official source queried: source permissions are an open decision"
            exc = self.exceptions.raise_exception(
                case_id=case_id, exception_type="unavailable", failure_class="policy_gate", accountable_queue="procurement_operations",
                reconciliation_path="Procurement operations collects the values by the manual route",
                correlation_id=actor.correlation_id, boundary_type="official_sources", integration_work_id=work.integration_work_id,
                agent_action_id=action.agent_action_id,
            )
            self._fallback_task(case_id, action, exc.exception_id, actor.correlation_id)
            self._audit(case_id, action, "prefill.source_fallback", actor.correlation_id)
        self.db.commit()
        return work, False

    def build_request(self, work: IntegrationWork) -> dict[str, Any]:
        evidence_id = uuid.UUID((work.request_summary_reference or "evidence:").split(":", 1)[1])
        evidence = self.reg.get_evidence(work.case_id, evidence_id)
        return {"operation": "prefill", "document_name": evidence.original_file_name if evidence else "", "purpose": PURPOSE}

    def apply_result(self, work: IntegrationWork, evidence: AdapterEvidence) -> None:
        case_id, corr = work.case_id, work.correlation_id
        if evidence.failure_class is not None:
            status = "Source Conflict" if evidence.failure_class == "conflict" else "Source Unavailable"
            action = self._action(case_id, status, f"Official source result: {evidence.outcome_summary}", corr, "Not Assessed")
            work.agent_action_id = action.agent_action_id
            exc = self.exceptions.raise_exception(
                case_id=case_id, exception_type="conflict" if evidence.failure_class == "conflict" else "unavailable",
                failure_class=work.failure_class or evidence.failure_class, accountable_queue="procurement_operations",
                reconciliation_path="Procurement operations collects the values by the manual route", correlation_id=corr,
                boundary_type="official_sources", integration_work_id=work.integration_work_id, agent_action_id=action.agent_action_id,
            )
            self._fallback_task(case_id, action, exc.exception_id, corr)
            self._audit(case_id, action, "prefill.source_failed", corr)
            return
        proposals = list((evidence.payload or {}).get("proposals", []))
        action = self._action(case_id, "Completed", f"{len(proposals)} values proposed from the uploaded document", corr)
        work.agent_action_id = action.agent_action_id
        written = 0
        for proposal in proposals:
            official = proposal.get("source") == "official"
            try:
                self.info.record_proposal(
                    case_id, str(proposal["field_key"]), str(proposal["value"]),
                    "official_source" if official else "uploaded_document",
                    f"{'Official source lookup' if official else 'Uploaded document'} {evidence.external_reference or ''}".strip(),
                    PURPOSE if official else None, action.agent_action_id, corr,
                )
                written += 1
            except Exception:  # noqa: BLE001 - a field with a supplier value is skipped, never overwritten
                continue
        self.reg.add(EvidenceReference(
            case_id=case_id, agent_action_id=action.agent_action_id, evidence_type="official_source_result",
            source_reference=f"prefill result {evidence.external_reference}", source_name="Official source", source_purpose=PURPOSE,
            observed_at=evidence.responded_at,
        ))
        self._audit(case_id, action, "prefill.proposed", corr, f"{written} proposed")

    def _audit(self, case_id: uuid.UUID, action: AgentAction, event: str, correlation_id: str, note: str | None = None) -> None:
        self.audit.record(AuditEventIn(
            case_id=case_id, event_type=event, entity_type="agent_action", entity_id=str(action.agent_action_id),
            actor_type="agent", agent_type="prefill", outcome_class="agent_assistance", resulting_status=action.action_status,
            purpose=PURPOSE, reason_reference=note, correlation_id=correlation_id,
        ))
