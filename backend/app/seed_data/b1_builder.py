"""Idempotent B1 demo cases (registration screen, held case, other suppliers). Skipped when the case reference exists."""

from __future__ import annotations

import datetime as dt
import hashlib
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import (
    AgentAction,
    AuditEvent,
    CaseCorrelation,
    CaseParticipant,
    EvidenceReference,
    ExceptionReconciliation,
    InformationItem,
    IntegrationWork,
    LifecycleGate,
    OnboardingCase,
    RegistrationFieldDefinition,
    RegistrationSubmission,
    ReviewTask,
    SupplierOrganization,
    UserAccount,
)
from app.seed_data.personas import SUPPLIER_BY_KEY, SupplierOrgSeed, stable_id

DAY = dt.datetime(2026, 12, 13, tzinfo=dt.UTC)
GATE_OWNER = "Supplier submits; Supplier Lifecycle and MDG validate"
EXTRA_FIELDS = [
    ("date_of_incorporation", "Date of incorporation", 100),
    ("business_type", "Business type", 110),
    ("small_business_status", "Small-business status", 120),
    ("bank_account_number", "Bank account number", 130),
]
EXTRA_SUPPLIERS = [
    SupplierOrgSeed("brightline", "SUP-BRIGHTLINE", "Brightline Components Ltd", "TAX-BL-0003", "IN"),
    SupplierOrgSeed("harbor", "SUP-HARBOR", "Harbor Metals Co", "TAX-HM-0004", "IN"),
]


def at(hour: int, minute: int) -> dt.datetime:
    return DAY.replace(hour=hour, minute=minute)


def uid(name: str) -> uuid.UUID:
    return stable_id(f"b1:{name}")


def user_id(login: str) -> uuid.UUID:
    return stable_id(f"user:{login}")


class Builder:
    """Adds rows for one case with stable ids."""

    def __init__(self, db: Session, key: str, reference: str, org: SupplierOrgSeed, created_by: str) -> None:
        self.db, self.key = db, key
        self.case_id = uid(f"case:{key}")
        self.org = org
        self.reference = reference
        self.created_by = created_by
        self.corr = f"seed-{key}"

    def add(self, row: Any) -> None:
        self.db.add(row)
        self.db.flush()

    def case(self, status: str, hold: str | None, hold_text: str | None, next_text: str, next_role: str, route: str | None = None) -> None:
        self.add(OnboardingCase(
            case_id=self.case_id, case_reference=self.reference, supplier_org_id=self.org.supplier_org_id, case_status=status,
            hold_reason_code=hold, hold_explanation=hold_text, next_action_text=next_text, next_action_owner_role=next_role,
            exception_route_summary=route, created_by_user_id=user_id(self.created_by), created_at=at(9, 0), updated_at=at(9, 45),
        ))

    def correlation(self, sll: str | None, mdg: str | None, itsm: str | None, status: str) -> None:
        self.add(CaseCorrelation(
            correlation_id=uid(f"corr:{self.key}"), case_id=self.case_id, supplier_reference=self.org.supplier_reference,
            supplier_lifecycle_reference=sll, master_data_reference=mdg, itsm_ticket_reference=itsm, correlation_status=status,
            observed_at=at(9, 12),
        ))

    def gate(self, status: str, hold: str | None = None, text: str | None = None, **extra: Any) -> uuid.UUID:
        gate_id = uid(f"gate:{self.key}")
        self.add(LifecycleGate(
            gate_id=gate_id, case_id=self.case_id, gate_type="registration", gate_status=status, accountable_owner=GATE_OWNER,
            hold_reason_code=hold, hold_explanation=text, **extra,
        ))
        return gate_id

    def participant(self, login: str, role: str, by: str = "meera.iyer") -> None:
        self.add(CaseParticipant(
            participant_id=uid(f"part:{self.key}:{login}"), case_id=self.case_id, user_id=user_id(login), participant_role=role,
            assigned_by_user_id=user_id(by), assigned_at=at(9, 1), starts_at=at(9, 1),
        ))

    def submission(self, login: str, tax: str | None = None) -> uuid.UUID:
        sid = uid(f"sub:{self.key}")
        self.add(RegistrationSubmission(
            submission_id=sid, case_id=self.case_id, sequence_number=1, submission_kind="initial", submitted_by_user_id=user_id(login),
            legal_entity_name=self.org.legal_entity_name, tax_identifier=tax or self.org.tax_identifier,
            country_code=self.org.country_code, correlation_id=self.corr, submitted_at=at(9, 10), created_at=at(9, 10),
        ))
        return sid

    def work(self, boundary: str, work_type: str, status: str, ref: str | None, sid: uuid.UUID, minute: int = 12, **extra: Any) -> uuid.UUID:
        wid = uid(f"work:{self.key}:{work_type}")
        self.add(IntegrationWork(
            integration_work_id=wid, case_id=self.case_id, boundary_type=boundary, work_type=work_type, work_status=status,
            initiating_component="case_lifecycle", authoritative_owner="Seeded retained system", external_reference=ref,
            request_summary_reference=str(sid), requested_at=at(9, 10), request_sent_at=at(9, minute),
            response_received_at=at(9, minute), attempt_count=1, max_attempts=1, correlation_id=self.corr, **extra,
        ))
        return wid

    def item(self, name: str, field: str, state: str, value: str, source_type: str, source: str, minute: int, *, satisfies: bool = False,
             supersedes: str | None = None, actor: str | None = None, action: uuid.UUID | None = None, purpose: str | None = None,
             sid: uuid.UUID | None = None, reason: str | None = None) -> uuid.UUID:
        iid = uid(f"item:{self.key}:{name}")
        self.add(InformationItem(
            information_id=iid, case_id=self.case_id, field_key=field, information_state=state, value_text=value, source_type=source_type,
            source_reference=source, source_purpose=purpose, classification="Confidential",
            supersedes_information_id=uid(f"item:{self.key}:{supersedes}") if supersedes else None, submission_id=sid,
            agent_action_id=action, actor_user_id=user_id(actor) if actor else None, satisfies_required_field=satisfies,
            state_reason=reason, correlation_id=self.corr, captured_at=at(9, minute), created_at=at(9, minute),
        ))
        return iid

    def evidence(self, name: str, etype: str, source: str, minute: int, gate_id: uuid.UUID, **extra: Any) -> None:
        self.add(EvidenceReference(
            evidence_id=uid(f"evidence:{self.key}:{name}"), case_id=self.case_id, gate_id=gate_id, evidence_type=etype,
            source_reference=source, classification="Confidential", observed_at=at(9, minute), created_at=at(9, minute), **extra,
        ))

    def upload(self, filename: str, media: str, size: int, gate_id: uuid.UUID, login: str) -> None:
        self.evidence(
            filename, "uploaded_document", f"upload:{filename}", 20, gate_id, original_file_name=filename, media_type=media,
            size_bytes=size, integrity_reference=hashlib.sha256(f"{self.key}:{filename}".encode()).hexdigest(),
            uploaded_by_user_id=user_id(login),
        )

    def agent(self, name: str, agent_type: str, action_type: str, output: str, status: str, explanation: str, minute: int,
              outcome: str | None = None) -> uuid.UUID:
        aid = uid(f"agent:{self.key}:{name}")
        failed = status != "Completed"
        self.add(AgentAction(
            agent_action_id=aid, case_id=self.case_id, agent_type=agent_type, action_type=action_type, output_class=output,
            action_status=status, outcome_status=outcome, explanation_reference=explanation, advances_gate=False,
            intervention_owner_role="compliance_risk_reviewer" if failed else None,
            intervention_action="Record a disposition" if failed else None,
            correlation_id=self.corr, occurred_at=at(9, minute), created_at=at(9, minute),
        ))
        return aid

    def task(self, name: str, gate_id: uuid.UUID, review_type: str, route: str, action: str, owner: str | None, minute: int,
             supplier_text: str | None = None, exception_id: uuid.UUID | None = None, action_id: uuid.UUID | None = None) -> None:
        self.add(ReviewTask(
            task_id=uid(f"task:{self.key}:{name}"), case_id=self.case_id, gate_id=gate_id, review_type=review_type, accountable_route=route,
            required_action_text=action, owner_user_id=user_id(owner) if owner else None, supplier_visible=supplier_text is not None,
            supplier_safe_action_text=supplier_text, exception_id=exception_id, agent_action_id=action_id, correlation_id=self.corr,
            created_at=at(9, minute), updated_at=at(9, minute),
        ))

    def exception(self, name: str, etype: str, failure: str, queue: str, path: str, owner: str, boundary: str, work_id: uuid.UUID | None) -> uuid.UUID:
        eid = uid(f"exc:{self.key}:{name}")
        self.add(ExceptionReconciliation(
            exception_id=eid, case_id=self.case_id, integration_work_id=work_id, exception_type=etype, failure_class=failure,
            boundary_type=boundary, resolution_status="Owner Assigned", accountable_queue=queue, reconciliation_path=path,
            reconciliation_owner_user_id=user_id(owner), raised_at=at(9, 12), owner_assigned_at=at(9, 13), correlation_id=self.corr,
        ))
        return eid

    def audit(self, event: str, minute: int, actor: str | None, outcome: str, entity: str, entity_id: str, *, status: str | None = None,
              prior: str | None = None, agent: str | None = None, actor_type: str | None = None) -> None:
        kind = actor_type or ("agent" if agent else ("user" if actor else "system"))
        self.add(AuditEvent(
            case_id=self.case_id, event_type=event, entity_type=entity, entity_id=entity_id, actor_type=kind,
            actor_user_id=user_id(actor) if actor else None, agent_type=agent, outcome_class=outcome, prior_status=prior,
            resulting_status=status, correlation_id=self.corr, occurred_at=at(9, minute),
        ))


def ensure_orgs_and_fields(db: Session) -> None:
    for org in EXTRA_SUPPLIERS:
        SUPPLIER_BY_KEY[org.key] = org
        if db.get(SupplierOrganization, org.supplier_org_id) is None:
            db.add(SupplierOrganization(
                supplier_org_id=org.supplier_org_id, supplier_reference=org.supplier_reference, legal_entity_name=org.legal_entity_name,
                tax_identifier=org.tax_identifier, country_code=org.country_code,
            ))
    for key, label, order in EXTRA_FIELDS:
        if db.get(RegistrationFieldDefinition, key) is None:
            db.add(RegistrationFieldDefinition(field_key=key, label=label, is_required=False, classification="Confidential", display_order=order))
    db.flush()


def case_exists(db: Session, key: str) -> bool:
    return db.get(OnboardingCase, uid(f"case:{key}")) is not None


def has_user(db: Session, login: str) -> bool:
    return db.get(UserAccount, user_id(login)) is not None
