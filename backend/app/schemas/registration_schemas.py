"""Registration, review-task, information, evidence and reference-data DTOs."""

from __future__ import annotations

import datetime as dt
import re
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.case_schemas import IntegrationWorkOut, LifecycleGateOut


class RegistrationSubmissionCreate(BaseModel):
    legal_entity_name: str = Field(min_length=1, max_length=300)
    tax_identifier: str = Field(min_length=1, max_length=60)
    country_code: str = Field(min_length=2, max_length=2)


class RegistrationResubmissionCreate(RegistrationSubmissionCreate):
    submission_kind: Literal["correction", "resubmission"]
    correction_reason_code: str | None = Field(default=None, max_length=40)


class RegistrationSubmissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    submission_id: uuid.UUID
    case_id: uuid.UUID
    sequence_number: int
    submission_kind: str
    submitted_by_user_id: uuid.UUID
    prior_submission_id: uuid.UUID | None = None
    legal_entity_name: str
    tax_identifier: str
    country_code: str
    correction_reason_code: str | None = None
    correlation_id: str
    submitted_at: dt.datetime
    created_at: dt.datetime


class RegistrationSubmissionResult(BaseModel):
    submission: RegistrationSubmissionOut
    gate: LifecycleGateOut
    queued_work: list[IntegrationWorkOut]


class RegistrationValidatedRecord(BaseModel):
    authoritative_reference: str = Field(min_length=1, max_length=120)
    outcome_source: Literal["human", "retained_system"]
    note: str | None = Field(default=None, max_length=500)


HoldReason = Literal[
    "duplicate_block", "identity_conflict", "tax_conflict", "bank_discrepancy", "missing_evidence",
    "unconfirmed_proposals", "kyc_pending", "kyc_resubmit", "source_unavailable", "source_conflict",
    "integration_uncertainty", "finance_tax_open", "compliance_risk_open",
]


class CorrectionRequestCreate(BaseModel):
    hold_reason_code: HoldReason
    required_action_text: str = Field(min_length=1, max_length=500)
    supplier_safe_action_text: str = Field(min_length=1, max_length=500)
    template_key: str | None = Field(default=None, max_length=80)


class ReviewTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    task_id: uuid.UUID
    case_id: uuid.UUID
    gate_id: uuid.UUID
    exception_id: uuid.UUID | None = None
    agent_action_id: uuid.UUID | None = None
    review_type: str
    task_status: str
    accountable_route: str
    owner_user_id: uuid.UUID | None = None
    required_action_text: str
    supplier_visible: bool
    supplier_safe_action_text: str | None = None
    disposition_code: str | None = None
    disposition_note: str | None = None
    dispositioned_by_user_id: uuid.UUID | None = None
    dispositioned_at: dt.datetime | None = None
    due_at: dt.datetime | None = None
    correlation_id: str
    created_at: dt.datetime
    updated_at: dt.datetime


class SupplierTaskOut(BaseModel):
    """Supplier projection of a task: template-safe text only."""

    task_id: uuid.UUID
    case_id: uuid.UUID
    review_type: str
    task_status: str
    supplier_safe_action_text: str | None = None
    created_at: dt.datetime


class InformationItemCreate(BaseModel):
    field_key: str = Field(min_length=1, max_length=80)
    value_text: str = Field(min_length=1, max_length=1000)
    submission_id: uuid.UUID | None = None


class InformationItemCorrection(BaseModel):
    value_text: str = Field(min_length=1, max_length=1000)
    state_reason: str = Field(min_length=1, max_length=300)


class InformationItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    information_id: uuid.UUID
    case_id: uuid.UUID
    field_key: str
    information_state: str
    value_text: str | None = None
    source_type: str
    source_reference: str
    source_purpose: str | None = None
    classification: str
    supersedes_information_id: uuid.UUID | None = None
    submission_id: uuid.UUID | None = None
    agent_action_id: uuid.UUID | None = None
    actor_user_id: uuid.UUID | None = None
    satisfies_required_field: bool
    state_reason: str | None = None
    correlation_id: str
    captured_at: dt.datetime
    created_at: dt.datetime


class PrefillRequest(BaseModel):
    evidence_id: uuid.UUID


class EvidenceDocumentCreate(BaseModel):
    original_file_name: str = Field(min_length=1, max_length=255)
    media_type: str = Field(min_length=1, max_length=100)
    size_bytes: int = Field(ge=0)
    integrity_reference: str = Field(min_length=64, max_length=64)
    information_id: uuid.UUID | None = None

    @field_validator("integrity_reference")
    @classmethod
    def _hex(cls, value: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ValueError("integrity_reference must be a lowercase hex SHA256")
        return value


class EvidenceReferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    evidence_id: uuid.UUID
    case_id: uuid.UUID
    information_id: uuid.UUID | None = None
    gate_id: uuid.UUID | None = None
    agent_action_id: uuid.UUID | None = None
    uploaded_by_user_id: uuid.UUID | None = None
    evidence_type: str
    original_file_name: str | None = None
    media_type: str | None = None
    size_bytes: int | None = None
    source_reference: str
    source_name: str | None = None
    source_purpose: str | None = None
    integrity_reference: str | None = None
    content_location_ref: str | None = None
    classification: str
    observed_at: dt.datetime
    created_at: dt.datetime


class RegistrationFieldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    field_key: str
    label: str
    is_required: bool
    classification: str
    display_order: int
    definition_status: str
    policy_key: str


class MessageTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    template_key: str
    channel_scope: str
    hold_reason_code: str | None = None
    subject_text: str
    body_text: str
    requested_action_text: str | None = None
    contains_internal_detail: bool
    represents_approval: bool
    approval_status: str
    approved_by_owner: str | None = None


class PolicyReferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    policy_key: str
    policy_domain: str
    description: str
    value_text: str | None = None
    value_status: str
    decision_owner: str
    source_reference: str
    policy_version: int
