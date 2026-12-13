"""Group 3 - case core: cases, correlations, participants, lifecycle gates."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import CheckConstraint, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import (
    HOLD_REASONS,
    PARTICIPANT_ROLES,
    created_at_col,
    fk,
    in_list,
    ts_col,
    updated_at_col,
    uuid_pk,
)

_HOLD_CHECK = "{col} IS NULL OR " + "{col} IN (" + ", ".join(f"'{v}'" for v in HOLD_REASONS) + ")"


class OnboardingCase(Base):
    __tablename__ = "onboarding_cases"
    __table_args__ = (
        UniqueConstraint("case_reference", name="uq_onboarding_cases_reference"),
        CheckConstraint("case_status IN ('Open', 'Held', 'Withdrawn')", name="status"),
        CheckConstraint("current_stage IN ('Registration')", name="stage"),
        CheckConstraint(_HOLD_CHECK.format(col="hold_reason_code"), name="hold_reason"),
        CheckConstraint("case_status <> 'Held' OR hold_reason_code IS NOT NULL", name="held_has_reason"),
        Index("ix_onboarding_cases_status_updated", "case_status", "updated_at"),
    )

    case_id: Mapped[uuid.UUID] = uuid_pk()
    case_reference: Mapped[str] = mapped_column(String(40), nullable=False)
    supplier_org_id: Mapped[uuid.UUID] = fk("supplier_organizations.supplier_org_id")
    case_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Open", server_default="Open")
    current_stage: Mapped[str] = mapped_column(
        String(40), nullable=False, default="Registration", server_default="Registration"
    )
    hold_reason_code: Mapped[str | None] = mapped_column(String(40), index=True)
    hold_explanation: Mapped[str | None] = mapped_column(String(500))
    next_action_text: Mapped[str | None] = mapped_column(String(500))
    next_action_owner_role: Mapped[str | None] = mapped_column(String(40))
    next_action_owner_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    exception_route_summary: Mapped[str | None] = mapped_column(String(300))
    created_by_user_id: Mapped[uuid.UUID] = fk("user_accounts.user_id")
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class CaseCorrelation(Base):
    __tablename__ = "case_correlations"
    __table_args__ = (
        UniqueConstraint("case_id", name="uq_case_correlations_case"),
        CheckConstraint("correlation_status IN ('Partial', 'Matched', 'Mismatch')", name="status"),
        CheckConstraint("vendor_code_reference IS NULL OR master_data_reference IS NOT NULL", name="no_portal_code"),
    )

    correlation_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    supplier_reference: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    supplier_lifecycle_reference: Mapped[str | None] = mapped_column(String(120), index=True)
    itsm_ticket_reference: Mapped[str | None] = mapped_column(String(120), index=True)
    master_data_reference: Mapped[str | None] = mapped_column(String(120), index=True)
    vendor_code_reference: Mapped[str | None] = mapped_column(String(120))
    reference_source_note: Mapped[str | None] = mapped_column(String(300))
    correlation_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Partial", server_default="Partial"
    )
    observed_at: Mapped[dt.datetime] = ts_col(now=True)
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class CaseParticipant(Base):
    __tablename__ = "case_participants"
    __table_args__ = (
        UniqueConstraint("case_id", "user_id", "participant_role", name="uq_case_participants_case_user_role"),
        CheckConstraint(in_list("participant_role", PARTICIPANT_ROLES), name="role"),
        CheckConstraint("participation_status IN ('Active', 'Revoked', 'Expired')", name="status"),
        CheckConstraint("(participation_status = 'Revoked') = (revoked_at IS NOT NULL)", name="revoked_pair"),
        CheckConstraint("ends_at IS NULL OR ends_at > starts_at", name="window"),
        Index("ix_case_participants_status_ends", "participation_status", "ends_at"),
    )

    participant_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    user_id: Mapped[uuid.UUID] = fk("user_accounts.user_id")
    participant_role: Mapped[str] = mapped_column(String(40), nullable=False)
    participation_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Active", server_default="Active"
    )
    assigned_by_user_id: Mapped[uuid.UUID] = fk("user_accounts.user_id")
    assigned_at: Mapped[dt.datetime] = ts_col(now=True)
    starts_at: Mapped[dt.datetime] = ts_col(now=True)
    ends_at: Mapped[dt.datetime | None] = ts_col()
    revoked_at: Mapped[dt.datetime | None] = ts_col()
    revoked_by_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class LifecycleGate(Base):
    __tablename__ = "lifecycle_gates"
    __table_args__ = (
        UniqueConstraint("case_id", "gate_type", name="uq_lifecycle_gates_case_type"),
        CheckConstraint("gate_type IN ('registration')", name="type"),
        CheckConstraint(
            "gate_type <> 'registration' OR gate_status IN "
            "('Draft', 'Submitted', 'Validation Held', 'Validated', 'Resubmission Required')",
            name="registration_status",
        ),
        CheckConstraint(
            "outcome_recorded_by_type IS NULL OR outcome_recorded_by_type IN ('supplier', 'human', 'retained_system')",
            name="recorded_by",
        ),
        CheckConstraint(
            "gate_status <> 'Validated' OR (decided_at IS NOT NULL AND "
            "outcome_recorded_by_type IN ('human', 'retained_system'))",
            name="validated_guard",
        ),
        CheckConstraint(
            "gate_status NOT IN ('Validation Held', 'Resubmission Required') OR hold_reason_code IS NOT NULL",
            name="held_reason",
        ),
        CheckConstraint(_HOLD_CHECK.format(col="hold_reason_code"), name="hold_reason_values"),
        Index("ix_lifecycle_gates_status", "gate_type", "gate_status"),
    )

    gate_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    gate_type: Mapped[str] = mapped_column(String(30), nullable=False)
    gate_status: Mapped[str] = mapped_column(String(30), nullable=False, default="Draft", server_default="Draft")
    accountable_owner: Mapped[str] = mapped_column(String(120), nullable=False)
    authoritative_reference: Mapped[str | None] = mapped_column(String(120))
    hold_reason_code: Mapped[str | None] = mapped_column(String(40))
    hold_explanation: Mapped[str | None] = mapped_column(String(500))
    outcome_recorded_by_type: Mapped[str | None] = mapped_column(String(20))
    decided_by_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    decided_at: Mapped[dt.datetime | None] = ts_col()
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()
