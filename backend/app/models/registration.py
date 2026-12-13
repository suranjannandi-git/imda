"""Group 5-6 - registration submissions, information items, evidence references, audit events."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import CHAR, Boolean, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import CLASSIFICATIONS, created_at_col, fk, in_list, ts_col, uuid_pk


class RegistrationSubmission(Base):
    __tablename__ = "registration_submissions"
    __table_args__ = (
        UniqueConstraint("case_id", "sequence_number", name="uq_registration_submissions_case_seq"),
        CheckConstraint("submission_kind IN ('initial', 'correction', 'resubmission')", name="kind"),
        CheckConstraint("sequence_number >= 1", name="seq"),
        CheckConstraint("(submission_kind = 'initial') = (prior_submission_id IS NULL)", name="prior"),
    )

    submission_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    submission_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    submitted_by_user_id: Mapped[uuid.UUID] = fk("user_accounts.user_id")
    prior_submission_id: Mapped[uuid.UUID | None] = fk("registration_submissions.submission_id", nullable=True)
    legal_entity_name: Mapped[str] = mapped_column(String(300), nullable=False)
    tax_identifier: Mapped[str] = mapped_column(String(60), nullable=False)
    country_code: Mapped[str] = mapped_column(CHAR(2), nullable=False)
    correction_reason_code: Mapped[str | None] = mapped_column(String(40))
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    submitted_at: Mapped[dt.datetime] = ts_col(now=True)
    created_at: Mapped[dt.datetime] = created_at_col()


class InformationItem(Base):
    __tablename__ = "information_items"
    __table_args__ = (
        CheckConstraint(
            in_list("information_state", ("proposed", "supplier_submitted", "supplier_confirmed", "corrected",
                                          "verified", "authoritative")),
            name="state",
        ),
        CheckConstraint(
            in_list("source_type", ("supplier_entry", "uploaded_document", "official_source", "supplier_lifecycle",
                                    "mdg", "accountable_reviewer")),
            name="source_type",
        ),
        CheckConstraint(in_list("classification", CLASSIFICATIONS), name="class"),
        CheckConstraint("information_state <> 'proposed' OR agent_action_id IS NOT NULL", name="proposed_by_agent"),
        CheckConstraint(
            "information_state <> 'supplier_confirmed' OR actor_user_id IS NOT NULL", name="confirmed_by_supplier"
        ),
        CheckConstraint(
            "NOT satisfies_required_field OR information_state IN "
            "('supplier_confirmed', 'corrected', 'verified', 'authoritative')",
            name="satisfies",
        ),
        CheckConstraint(
            "information_state <> 'authoritative' OR source_type IN "
            "('supplier_lifecycle', 'mdg', 'accountable_reviewer')",
            name="authoritative_source",
        ),
        CheckConstraint("source_type <> 'official_source' OR source_purpose IS NOT NULL", name="official_purpose"),
        Index("ix_information_items_case_field", "case_id", "field_key", "captured_at"),
        Index("ix_information_items_state", "case_id", "information_state"),
    )

    information_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    field_key: Mapped[str] = mapped_column(
        String(80), ForeignKey("registration_field_definitions.field_key"), nullable=False, index=True
    )
    information_state: Mapped[str] = mapped_column(String(30), nullable=False)
    value_text: Mapped[str | None] = mapped_column(String(1000))
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_reference: Mapped[str] = mapped_column(String(300), nullable=False)
    source_purpose: Mapped[str | None] = mapped_column(String(200))
    classification: Mapped[str] = mapped_column(
        String(30), nullable=False, default="Confidential", server_default="Confidential"
    )
    supersedes_information_id: Mapped[uuid.UUID | None] = fk("information_items.information_id", nullable=True)
    submission_id: Mapped[uuid.UUID | None] = fk("registration_submissions.submission_id", nullable=True)
    agent_action_id: Mapped[uuid.UUID | None] = fk("agent_actions.agent_action_id", nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    satisfies_required_field: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    state_reason: Mapped[str | None] = mapped_column(String(300))
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    captured_at: Mapped[dt.datetime] = ts_col(now=True)
    created_at: Mapped[dt.datetime] = created_at_col()


class EvidenceReference(Base):
    __tablename__ = "evidence_references"
    __table_args__ = (
        CheckConstraint(
            in_list("evidence_type", ("uploaded_document", "official_source_result", "mdg_validation_result",
                                      "supplier_lifecycle_result", "kyc_source_result",
                                      "reviewer_disposition_reference")),
            name="type",
        ),
        CheckConstraint(in_list("classification", CLASSIFICATIONS), name="class"),
        CheckConstraint("size_bytes IS NULL OR size_bytes >= 0", name="size"),
        CheckConstraint(
            "evidence_type NOT IN ('official_source_result', 'kyc_source_result') "
            "OR (source_name IS NOT NULL AND source_purpose IS NOT NULL)",
            name="official_purpose",
        ),
        Index("ix_evidence_references_case", "case_id", "observed_at"),
    )

    evidence_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    information_id: Mapped[uuid.UUID | None] = fk("information_items.information_id", nullable=True)
    gate_id: Mapped[uuid.UUID | None] = fk("lifecycle_gates.gate_id", nullable=True)
    agent_action_id: Mapped[uuid.UUID | None] = fk("agent_actions.agent_action_id", nullable=True)
    uploaded_by_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    evidence_type: Mapped[str] = mapped_column(String(30), nullable=False)
    original_file_name: Mapped[str | None] = mapped_column(String(255))
    media_type: Mapped[str | None] = mapped_column(String(100))
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    source_reference: Mapped[str] = mapped_column(String(300), nullable=False)
    source_name: Mapped[str | None] = mapped_column(String(120))
    source_purpose: Mapped[str | None] = mapped_column(String(200))
    integrity_reference: Mapped[str | None] = mapped_column(CHAR(64))
    content_location_ref: Mapped[str | None] = mapped_column(String(300))
    classification: Mapped[str] = mapped_column(
        String(30), nullable=False, default="Confidential", server_default="Confidential"
    )
    observed_at: Mapped[dt.datetime] = ts_col(now=True)
    created_at: Mapped[dt.datetime] = created_at_col()


class AuditEvent(Base):
    """Append-only. No repository or service exposes update or delete."""

    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint("severity IN ('info', 'notice', 'warning', 'error', 'critical')", name="severity"),
        CheckConstraint("actor_type IN ('user', 'agent', 'retained_system', 'system')", name="actor_type"),
        CheckConstraint("agent_type IS NULL OR agent_type IN ('orchestrator', 'prefill', 'kyc')", name="agent_type"),
        CheckConstraint("(actor_type = 'agent') = (agent_type IS NOT NULL)", name="agent_pair"),
        CheckConstraint(
            in_list("outcome_class", ("agent_assistance", "accountable_human_outcome", "retained_system_outcome",
                                      "integration_event", "security_event", "system_event")),
            name="outcome_class",
        ),
        CheckConstraint("actor_type <> 'agent' OR outcome_class = 'agent_assistance'", name="agent_is_assistance"),
        Index("ix_audit_events_case_occurred", "case_id", "occurred_at"),
        Index("ix_audit_events_type_occurred", "event_type", "occurred_at"),
        Index("ix_audit_events_entity", "entity_type", "entity_id"),
    )

    audit_event_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[uuid.UUID | None] = fk("onboarding_cases.case_id", nullable=True)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False, default="info", server_default="info")
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64))
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    agent_type: Mapped[str | None] = mapped_column(String(20))
    outcome_class: Mapped[str] = mapped_column(String(30), nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(300))
    purpose: Mapped[str | None] = mapped_column(String(200))
    prior_status: Mapped[str | None] = mapped_column(String(40))
    resulting_status: Mapped[str | None] = mapped_column(String(40))
    accountable_outcome: Mapped[str | None] = mapped_column(String(200))
    override_or_escalation: Mapped[str | None] = mapped_column(String(200))
    reason_reference: Mapped[str | None] = mapped_column(String(300))
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    occurred_at: Mapped[dt.datetime] = ts_col(now=True)
