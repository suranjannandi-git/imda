"""Case, correlation, gate and integration-work transport DTOs."""

from __future__ import annotations

import datetime as dt
import uuid

from pydantic import BaseModel, ConfigDict, Field


class OnboardingCaseCreate(BaseModel):
    supplier_org_id: uuid.UUID | None = None
    legal_entity_name: str = Field(min_length=1, max_length=300)
    tax_identifier: str = Field(min_length=1, max_length=60)
    country_code: str = Field(min_length=2, max_length=2)


class OnboardingCaseOut(BaseModel):
    """Staff view. The supplier view sets the two internal fields to None and excludes them."""

    model_config = ConfigDict(from_attributes=True)

    case_id: uuid.UUID
    case_reference: str
    supplier_org_id: uuid.UUID
    case_status: str
    current_stage: str
    hold_reason_code: str | None = None
    hold_explanation: str | None = None
    next_action_text: str | None = None
    next_action_owner_role: str | None = None
    next_action_owner_user_id: uuid.UUID | None = None
    exception_route_summary: str | None = None
    created_by_user_id: uuid.UUID
    created_at: dt.datetime
    updated_at: dt.datetime
    registration_gate_status: str | None = None


class SupplierCaseOut(BaseModel):
    """Supplier projection: no hold explanation, no exception route summary."""

    model_config = ConfigDict(from_attributes=True)

    case_id: uuid.UUID
    case_reference: str
    supplier_org_id: uuid.UUID
    case_status: str
    current_stage: str
    hold_reason_code: str | None = None
    next_action_text: str | None = None
    next_action_owner_role: str | None = None
    created_by_user_id: uuid.UUID
    created_at: dt.datetime
    updated_at: dt.datetime
    registration_gate_status: str | None = None


class CaseCorrelationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    correlation_id: uuid.UUID
    case_id: uuid.UUID
    supplier_reference: str
    supplier_lifecycle_reference: str | None = None
    itsm_ticket_reference: str | None = None
    master_data_reference: str | None = None
    vendor_code_reference: str | None = None
    reference_source_note: str | None = None
    correlation_status: str
    observed_at: dt.datetime
    created_at: dt.datetime
    updated_at: dt.datetime


class LifecycleGateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    gate_id: uuid.UUID
    case_id: uuid.UUID
    gate_type: str
    gate_status: str
    accountable_owner: str
    authoritative_reference: str | None = None
    hold_reason_code: str | None = None
    hold_explanation: str | None = None
    outcome_recorded_by_type: str | None = None
    decided_by_user_id: uuid.UUID | None = None
    decided_at: dt.datetime | None = None
    created_at: dt.datetime
    updated_at: dt.datetime


class IntegrationWorkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    integration_work_id: uuid.UUID
    case_id: uuid.UUID
    boundary_type: str
    work_type: str
    work_status: str
    initiating_component: str
    agent_action_id: uuid.UUID | None = None
    authoritative_owner: str
    external_reference: str | None = None
    request_summary_reference: str | None = None
    response_summary_reference: str | None = None
    requested_at: dt.datetime
    request_sent_at: dt.datetime | None = None
    response_received_at: dt.datetime | None = None
    outcome_summary: str | None = None
    failure_class: str | None = None
    is_idempotent: bool
    attempt_count: int
    max_attempts: int
    next_attempt_at: dt.datetime | None = None
    claimed_by: str | None = None
    claimed_until: dt.datetime | None = None
    manual_fallback_status: str
    correlation_id: str
    created_at: dt.datetime
    updated_at: dt.datetime
