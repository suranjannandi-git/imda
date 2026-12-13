"""Group 2 - policy and reference data (written by the seed only)."""

from __future__ import annotations

import datetime as dt

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, false
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import CLASSIFICATIONS, HOLD_REASONS, created_at_col, in_list, updated_at_col


class PolicyReference(Base):
    __tablename__ = "policy_references"
    __table_args__ = (
        CheckConstraint("value_status IN ('Open Decision', 'Proposed Target', 'Ratified')", name="status"),
        CheckConstraint("value_status = 'Open Decision' OR value_text IS NOT NULL", name="value"),
    )

    policy_key: Mapped[str] = mapped_column(String(100), primary_key=True)
    policy_domain: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    value_text: Mapped[str | None] = mapped_column(String(500))
    value_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Open Decision", server_default="Open Decision"
    )
    decision_owner: Mapped[str] = mapped_column(String(120), nullable=False)
    source_reference: Mapped[str] = mapped_column(String(120), nullable=False)
    policy_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class RegistrationFieldDefinition(Base):
    __tablename__ = "registration_field_definitions"
    __table_args__ = (
        CheckConstraint(in_list("classification", CLASSIFICATIONS), name="class"),
        CheckConstraint("definition_status IN ('Proposed', 'Ratified')", name="status"),
    )

    field_key: Mapped[str] = mapped_column(String(80), primary_key=True)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False)
    classification: Mapped[str] = mapped_column(String(30), nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False)
    definition_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Proposed", server_default="Proposed"
    )
    policy_key: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("policy_references.policy_key"),
        nullable=False,
        default="registration.field_definitions",
        server_default="registration.field_definitions",
        index=True,
    )
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class SupplierMessageTemplate(Base):
    __tablename__ = "supplier_message_templates"
    __table_args__ = (
        CheckConstraint("channel_scope IN ('any', 'portal_inbox', 'email', 'messaging', 'sms')", name="channel"),
        CheckConstraint("hold_reason_code IS NULL OR " + in_list("hold_reason_code", HOLD_REASONS), name="hold"),
        CheckConstraint("NOT contains_internal_detail", name="no_internal"),
        CheckConstraint("NOT represents_approval", name="no_approval"),
        CheckConstraint("approval_status IN ('Proposed', 'Approved')", name="status"),
    )

    template_key: Mapped[str] = mapped_column(String(80), primary_key=True)
    channel_scope: Mapped[str] = mapped_column(String(20), nullable=False)
    hold_reason_code: Mapped[str | None] = mapped_column(String(40), index=True)
    subject_text: Mapped[str] = mapped_column(String(200), nullable=False)
    body_text: Mapped[str] = mapped_column(String(1000), nullable=False)
    requested_action_text: Mapped[str | None] = mapped_column(String(500))
    contains_internal_detail: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    represents_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    approval_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Proposed", server_default="Proposed"
    )
    approved_by_owner: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class ReportMeasureDefinition(Base):
    __tablename__ = "report_measure_definitions"
    __table_args__ = (
        CheckConstraint("target_status IN ('No approved target', 'Target ratified')", name="target"),
    )

    measure_key: Mapped[str] = mapped_column(String(60), primary_key=True)
    measure_name: Mapped[str] = mapped_column(String(120), nullable=False)
    definition_text: Mapped[str] = mapped_column(String(800), nullable=False)
    source_entities: Mapped[str] = mapped_column(String(300), nullable=False)
    target_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="No approved target", server_default="No approved target"
    )
    definition_owner: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()
