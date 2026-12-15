"""B3 transport DTOs: routed tasks, exceptions, ITSM links, notifications, control room."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ReviewType = Literal["finance_tax_validation", "compliance_risk_kyc_pending", "supplier_correction", "source_fallback",
                     "delivery_followup", "reconciliation_followup"]
Route = Literal["finance_tax", "compliance_risk", "supplier", "procurement_operations", "operations", "system_owner"]
Queue = Literal["procurement_operations", "finance_tax", "compliance_risk", "operations", "system_owner"]
Disposition = Literal["resolved", "resubmission_requested", "escalated", "fallback_completed", "no_action_required"]
Boundary = Literal["supplier_lifecycle", "mdg_vendor_master", "itsm", "official_sources", "notification_provider"]
ExceptionType = Literal["timeout", "conflict", "unavailable", "correlation_mismatch", "delivery_failure", "agent_low_confidence",
                        "agent_exception", "ambiguous_non_idempotent"]
FailureClass = Literal["validation", "authorization", "policy_gate", "dependency", "conflict", "internal"]
Channel = Literal["portal_inbox", "email", "messaging", "sms"]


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


class ReviewTaskCreate(BaseModel):
    review_type: ReviewType
    accountable_route: Route
    owner_user_id: uuid.UUID | None = None
    exception_id: uuid.UUID | None = None
    required_action_text: str = Field(min_length=1, max_length=500)
    supplier_visible: bool = False
    supplier_safe_action_text: str | None = Field(None, max_length=500)
    due_at: dt.datetime | None = None


class ReviewTaskAssign(BaseModel):
    owner_user_id: uuid.UUID


class ReviewTaskDisposition(BaseModel):
    disposition_code: Disposition
    disposition_note: str = Field(min_length=1, max_length=500)


class ManualSupportRequest(BaseModel):
    reason_text: str = Field(min_length=1, max_length=500)
    preferred_contact: str | None = Field(None, max_length=200)


class ExceptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    exception_id: uuid.UUID
    case_id: uuid.UUID
    integration_work_id: uuid.UUID | None = None
    agent_action_id: uuid.UUID | None = None
    exception_type: str
    failure_class: str
    boundary_type: str | None = None
    resolution_status: str
    accountable_queue: str
    reconciliation_owner_user_id: uuid.UUID | None = None
    reconciliation_path: str
    disputed_facts_reference: str | None = None
    manual_fallback_reference: str | None = None
    escalation_reference: str | None = None
    resolution_summary: str | None = None
    resolved_by_type: str | None = None
    resolved_by_user_id: uuid.UUID | None = None
    raised_at: dt.datetime
    owner_assigned_at: dt.datetime | None = None
    resolved_at: dt.datetime | None = None
    correlation_id: str
    created_at: dt.datetime
    updated_at: dt.datetime


class ExceptionCreate(BaseModel):
    case_id: uuid.UUID
    integration_work_id: uuid.UUID | None = None
    agent_action_id: uuid.UUID | None = None
    exception_type: ExceptionType
    failure_class: FailureClass
    boundary_type: Boundary | None = None
    accountable_queue: Queue
    reconciliation_owner_user_id: uuid.UUID | None = None
    reconciliation_path: str = Field(min_length=1, max_length=500)
    disputed_facts_reference: str | None = Field(None, max_length=300)


class ExceptionOwnerAssign(BaseModel):
    reconciliation_owner_user_id: uuid.UUID


class ManualFallbackStart(BaseModel):
    manual_fallback_reference: str = Field(min_length=1, max_length=300)
    escalation_reference: str | None = Field(None, max_length=300)


class ExceptionResolve(BaseModel):
    resolution_summary: str = Field(min_length=1, max_length=500)
    resolved_by_type: Literal["human", "retained_system"]


class ItsmLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    itsm_link_id: uuid.UUID
    case_id: uuid.UUID
    integration_work_id: uuid.UUID | None = None
    agent_action_id: uuid.UUID | None = None
    ticket_reference: str
    ticket_kind: str
    ticket_state: str
    is_ticket_status_only: bool
    state_observed_at: dt.datetime
    last_update_summary: str | None = None
    correlation_id: str
    created_at: dt.datetime
    updated_at: dt.datetime


class ItsmSyncRequest(BaseModel):
    ticket_kind: Literal["onboarding", "risk"]
    update_summary: str | None = Field(None, max_length=300)


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    delivery_id: uuid.UUID
    case_id: uuid.UUID
    recipient_user_id: uuid.UUID
    agent_action_id: uuid.UUID | None = None
    integration_work_id: uuid.UUID | None = None
    template_key: str
    channel: str
    delivery_status: str
    consent_reference: str | None = None
    return_link_path: str
    provider_reference: str | None = None
    failure_reason: str | None = None
    followup_task_id: uuid.UUID | None = None
    queued_at: dt.datetime
    sent_at: dt.datetime | None = None
    delivered_at: dt.datetime | None = None
    correlation_id: str
    created_at: dt.datetime
    updated_at: dt.datetime


class SupplierNotificationOut(BaseModel):
    """Supplier projection: template wording, status and return link only."""

    delivery_id: uuid.UUID
    case_id: uuid.UUID
    channel: str
    delivery_status: str
    subject_text: str
    body_text: str
    return_link_path: str
    queued_at: dt.datetime


class NotificationDispatchRequest(BaseModel):
    recipient_user_id: uuid.UUID
    template_key: str = Field(min_length=1, max_length=80)
    channel: Channel


class ControlRoomCaseOut(BaseModel):
    """Derived metadata only: no hold explanation, exception route, tax identifier or evidence values."""

    case_id: uuid.UUID
    case_reference: str
    supplier_reference: str
    supplier_name: str
    case_status: str
    current_stage: str
    registration_gate_status: str | None = None
    hold_reason_code: str | None = None
    next_action_text: str | None = None
    pending_owner_user_id: uuid.UUID | None = None
    pending_owner_role: str | None = None
    open_task_count: int
    open_exception_count: int
    oldest_open_item_raised_at: dt.datetime | None = None
    updated_at: dt.datetime
