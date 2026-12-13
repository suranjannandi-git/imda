"""B2 transport DTOs: KYC checks, audit events, report measures, supplier status."""

from __future__ import annotations

import datetime as dt
import uuid

from pydantic import BaseModel, ConfigDict

from app.schemas.case_schemas import IntegrationWorkOut

NO_GATE_NOTE = "No KYC result clears the registration gate; an accountable person records Validated."


class AgentActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    agent_action_id: uuid.UUID
    case_id: uuid.UUID
    agent_type: str
    action_type: str
    output_class: str
    action_status: str
    outcome_status: str | None = None
    explanation_reference: str
    confidence_flag: str | None = None
    advances_gate: bool
    intervention_owner_role: str | None = None
    intervention_action: str | None = None
    intervention_disposition: str | None = None
    override_of_agent_action_id: uuid.UUID | None = None
    correlation_id: str
    occurred_at: dt.datetime
    created_at: dt.datetime


class KycCheckRequestResult(BaseModel):
    queued_work: IntegrationWorkOut
    note: str = NO_GATE_NOTE


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    audit_event_id: int
    case_id: uuid.UUID | None = None
    event_type: str
    severity: str
    entity_type: str
    entity_id: str | None = None
    actor_type: str
    actor_user_id: uuid.UUID | None = None
    agent_type: str | None = None
    outcome_class: str
    source_reference: str | None = None
    purpose: str | None = None
    prior_status: str | None = None
    resulting_status: str | None = None
    accountable_outcome: str | None = None
    override_or_escalation: str | None = None
    reason_reference: str | None = None
    correlation_id: str
    occurred_at: dt.datetime


class ReportMeasureDefinitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    measure_key: str
    measure_name: str
    definition_text: str
    source_entities: str
    target_status: str
    definition_owner: str


class ReportGroup(BaseModel):
    label: str
    value: float
    unit: str | None = None


class ReportMeasureResult(BaseModel):
    definition: ReportMeasureDefinitionOut
    as_of: dt.datetime
    groups: list[ReportGroup]
    total_groups: int


class SupplierStatus(BaseModel):
    case_id: uuid.UUID
    case_reference: str
    stage: str
    registration_status_text: str
    requested_action_text: str | None = None
    resubmission_explanation: str | None = None
    proposals_awaiting_confirmation: int
    manual_support_available: bool
    deferred_stages_text: str
    updated_at: dt.datetime
