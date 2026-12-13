"""Group 4 - work: agent actions, integration work, idempotency, exceptions, review tasks, ITSM, notifications."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, UniqueConstraint, false, true
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models._base import (
    BOUNDARY_TYPES,
    FAILURE_CLASSES,
    created_at_col,
    fk,
    in_list,
    ts_col,
    updated_at_col,
    uuid_pk,
)

_INTERVENTION_ROLES = (
    "procurement_coordinator", "finance_tax_reviewer", "compliance_risk_reviewer", "operations_user", "system_owner",
)


class AgentAction(Base):
    __tablename__ = "agent_actions"
    __table_args__ = (
        CheckConstraint("agent_type IN ('orchestrator', 'prefill', 'kyc')", name="agent_type"),
        CheckConstraint(
            in_list(
                "action_type",
                ("route_task", "itsm_create_or_update", "notification_dispatch", "escalation",
                 "manual_fallback_start", "prefill_proposal", "official_source_check"),
            ),
            name="action_type",
        ),
        CheckConstraint(
            "(agent_type = 'orchestrator' AND action_type IN ('route_task', 'itsm_create_or_update', "
            "'notification_dispatch', 'escalation', 'manual_fallback_start')) "
            "OR (agent_type = 'prefill' AND action_type = 'prefill_proposal') "
            "OR (agent_type = 'kyc' AND action_type = 'official_source_check')",
            name="agent_action_pair",
        ),
        CheckConstraint(
            in_list("output_class", ("proposal", "check", "recommendation", "routing_action", "communication",
                                     "escalation")),
            name="output_class",
        ),
        CheckConstraint(
            in_list("action_status", ("Completed", "Failed", "Source Unavailable", "Source Conflict",
                                      "Low Confidence")),
            name="status",
        ),
        CheckConstraint(
            "outcome_status IS NULL OR (agent_type = 'kyc' AND outcome_status IN ('Approve', 'Resubmit', 'Pending'))",
            name="outcome",
        ),
        CheckConstraint(
            "NOT (agent_type = 'kyc' AND action_status = 'Completed') OR outcome_status IS NOT NULL",
            name="kyc_completed",
        ),
        CheckConstraint("confidence_flag IS NULL OR confidence_flag IN ('Low', 'Not Assessed')", name="confidence"),
        CheckConstraint("advances_gate = FALSE", name="never_advances_gate"),
        CheckConstraint(
            "intervention_owner_role IS NULL OR " + in_list("intervention_owner_role", _INTERVENTION_ROLES),
            name="intervention_role",
        ),
        CheckConstraint(
            "action_status = 'Completed' OR (intervention_owner_role IS NOT NULL AND intervention_action IS NOT NULL)",
            name="exception_routes",
        ),
        Index("ix_agent_actions_case_occurred", "case_id", "occurred_at"),
        Index("ix_agent_actions_agent_status", "agent_type", "action_status"),
    )

    agent_action_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    agent_type: Mapped[str] = mapped_column(String(20), nullable=False)
    action_type: Mapped[str] = mapped_column(String(40), nullable=False)
    output_class: Mapped[str] = mapped_column(String(20), nullable=False)
    action_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="Completed", server_default="Completed"
    )
    outcome_status: Mapped[str | None] = mapped_column(String(20))
    explanation_reference: Mapped[str] = mapped_column(String(300), nullable=False)
    confidence_flag: Mapped[str | None] = mapped_column(String(20))
    advances_gate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    intervention_owner_role: Mapped[str | None] = mapped_column(String(40))
    intervention_action: Mapped[str | None] = mapped_column(String(300))
    intervention_disposition: Mapped[str | None] = mapped_column(String(300))
    override_of_agent_action_id: Mapped[uuid.UUID | None] = fk("agent_actions.agent_action_id", nullable=True)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    occurred_at: Mapped[dt.datetime] = ts_col(now=True)
    created_at: Mapped[dt.datetime] = created_at_col()


class IntegrationWork(Base):
    __tablename__ = "integration_works"
    __table_args__ = (
        CheckConstraint(in_list("boundary_type", BOUNDARY_TYPES), name="boundary"),
        CheckConstraint(
            in_list(
                "work_type",
                ("supplier_lifecycle_sync", "mdg_validation_request", "itsm_create_or_update",
                 "official_source_prefill", "official_source_kyc_check", "notification_dispatch"),
            ),
            name="work_type",
        ),
        CheckConstraint(
            "(boundary_type = 'supplier_lifecycle' AND work_type = 'supplier_lifecycle_sync') "
            "OR (boundary_type = 'mdg_vendor_master' AND work_type = 'mdg_validation_request') "
            "OR (boundary_type = 'itsm' AND work_type = 'itsm_create_or_update') "
            "OR (boundary_type = 'official_sources' AND work_type IN "
            "('official_source_prefill', 'official_source_kyc_check')) "
            "OR (boundary_type = 'notification_provider' AND work_type = 'notification_dispatch')",
            name="boundary_work",
        ),
        CheckConstraint(
            in_list("work_status", ("Queued", "In Progress", "Succeeded", "Failed", "Timed Out", "Conflict",
                                    "Retry Scheduled", "Needs Reconciliation", "Manual Fallback")),
            name="status",
        ),
        CheckConstraint(
            in_list("initiating_component", ("case_lifecycle", "supplier_profile_evidence", "routed_tasks",
                                             "orchestrator_agent", "prefill_agent", "kyc_agent")),
            name="initiator",
        ),
        CheckConstraint("failure_class IS NULL OR " + in_list("failure_class", FAILURE_CLASSES), name="failure_class"),
        CheckConstraint(
            in_list("manual_fallback_status", ("None", "Requested", "Active", "Completed")), name="fallback"
        ),
        CheckConstraint("attempt_count >= 0 AND max_attempts >= 1", name="attempts"),
        CheckConstraint("is_idempotent OR max_attempts = 1", name="non_idempotent_single"),
        CheckConstraint(
            "work_status NOT IN ('Failed', 'Timed Out', 'Conflict', 'Needs Reconciliation') "
            "OR failure_class IS NOT NULL",
            name="failure_has_class",
        ),
        Index("ix_integration_works_case_requested", "case_id", "requested_at"),
        Index("ix_integration_works_queue", "work_status", "next_attempt_at"),
        Index("ix_integration_works_boundary_status", "boundary_type", "work_status"),
    )

    integration_work_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    boundary_type: Mapped[str] = mapped_column(String(30), nullable=False)
    work_type: Mapped[str] = mapped_column(String(40), nullable=False)
    work_status: Mapped[str] = mapped_column(String(30), nullable=False, default="Queued", server_default="Queued")
    initiating_component: Mapped[str] = mapped_column(String(40), nullable=False)
    agent_action_id: Mapped[uuid.UUID | None] = fk("agent_actions.agent_action_id", nullable=True)
    authoritative_owner: Mapped[str] = mapped_column(String(120), nullable=False)
    external_reference: Mapped[str | None] = mapped_column(String(160), index=True)
    request_summary_reference: Mapped[str | None] = mapped_column(String(300))
    response_summary_reference: Mapped[str | None] = mapped_column(String(300))
    requested_at: Mapped[dt.datetime] = ts_col(now=True)
    request_sent_at: Mapped[dt.datetime | None] = ts_col()
    response_received_at: Mapped[dt.datetime | None] = ts_col()
    outcome_summary: Mapped[str | None] = mapped_column(String(500))
    failure_class: Mapped[str | None] = mapped_column(String(20))
    is_idempotent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    next_attempt_at: Mapped[dt.datetime | None] = ts_col()
    claimed_by: Mapped[str | None] = mapped_column(String(80))
    claimed_until: Mapped[dt.datetime | None] = ts_col()
    manual_fallback_status: Mapped[str] = mapped_column(String(20), nullable=False, default="None",
                                                        server_default="None")
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (
        UniqueConstraint("operation_scope", "idempotency_key_hash", name="uq_idempotency_records_scope_key"),
        CheckConstraint(
            in_list(
                "operation_scope",
                ("case_create", "registration_submit", "registration_resubmit", "information_confirm",
                 "validation_request", "kyc_check_request", "notification_dispatch", "itsm_sync",
                 "review_task_disposition"),
            ),
            name="scope",
        ),
        CheckConstraint("completion_status IN ('In Progress', 'Completed', 'Failed')", name="status"),
    )

    idempotency_id: Mapped[uuid.UUID] = uuid_pk()
    operation_scope: Mapped[str] = mapped_column(String(60), nullable=False)
    idempotency_key_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    requested_by_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    case_id: Mapped[uuid.UUID | None] = fk("onboarding_cases.case_id", nullable=True)
    integration_work_id: Mapped[uuid.UUID | None] = fk("integration_works.integration_work_id", nullable=True)
    completion_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="In Progress", server_default="In Progress"
    )
    response_status_code: Mapped[int | None] = mapped_column(Integer)
    result_reference: Mapped[str | None] = mapped_column(String(160))
    expires_at: Mapped[dt.datetime] = ts_col(nullable=False, index=True)
    retention_policy_key: Mapped[str] = mapped_column(
        String(100), ForeignKey("policy_references.policy_key"), nullable=False,
        default="idempotency.retention", server_default="idempotency.retention", index=True,
    )
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class ExceptionReconciliation(Base):
    __tablename__ = "exception_reconciliations"
    __table_args__ = (
        CheckConstraint(
            in_list("exception_type", ("timeout", "conflict", "unavailable", "correlation_mismatch",
                                       "delivery_failure", "agent_low_confidence", "agent_exception",
                                       "ambiguous_non_idempotent")),
            name="type",
        ),
        CheckConstraint(in_list("failure_class", FAILURE_CLASSES), name="failure"),
        CheckConstraint("boundary_type IS NULL OR " + in_list("boundary_type", BOUNDARY_TYPES), name="boundary"),
        CheckConstraint(
            in_list("resolution_status", ("Open", "Owner Assigned", "Manual Fallback Active", "Resolved")),
            name="status",
        ),
        CheckConstraint(
            in_list("accountable_queue", ("procurement_operations", "finance_tax", "compliance_risk", "operations",
                                          "system_owner")),
            name="queue",
        ),
        CheckConstraint("resolved_by_type IS NULL OR resolved_by_type IN ('human', 'retained_system')",
                        name="resolver_type"),
        CheckConstraint(
            "(resolution_status = 'Resolved') = (resolved_at IS NOT NULL AND resolved_by_type IS NOT NULL)",
            name="resolved_pair",
        ),
        Index("ix_exception_reconciliations_open", "resolution_status", "raised_at"),
    )

    exception_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    integration_work_id: Mapped[uuid.UUID | None] = fk("integration_works.integration_work_id", nullable=True)
    agent_action_id: Mapped[uuid.UUID | None] = fk("agent_actions.agent_action_id", nullable=True)
    exception_type: Mapped[str] = mapped_column(String(30), nullable=False)
    failure_class: Mapped[str] = mapped_column(String(20), nullable=False)
    boundary_type: Mapped[str | None] = mapped_column(String(30))
    resolution_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Open", server_default="Open")
    accountable_queue: Mapped[str] = mapped_column(String(40), nullable=False)
    reconciliation_owner_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    reconciliation_path: Mapped[str] = mapped_column(String(500), nullable=False)
    disputed_facts_reference: Mapped[str | None] = mapped_column(String(300))
    manual_fallback_reference: Mapped[str | None] = mapped_column(String(300))
    escalation_reference: Mapped[str | None] = mapped_column(String(300))
    resolution_summary: Mapped[str | None] = mapped_column(String(500))
    resolved_by_type: Mapped[str | None] = mapped_column(String(20))
    resolved_by_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    raised_at: Mapped[dt.datetime] = ts_col(now=True)
    owner_assigned_at: Mapped[dt.datetime | None] = ts_col()
    resolved_at: Mapped[dt.datetime | None] = ts_col()
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class ReviewTask(Base):
    __tablename__ = "review_tasks"
    __table_args__ = (
        CheckConstraint(
            in_list("review_type", ("finance_tax_validation", "compliance_risk_kyc_pending", "supplier_correction",
                                    "source_fallback", "delivery_followup", "reconciliation_followup")),
            name="type",
        ),
        CheckConstraint("task_status IN ('Open', 'In Progress', 'Dispositioned', 'Cancelled')", name="status"),
        CheckConstraint(
            in_list("accountable_route", ("finance_tax", "compliance_risk", "supplier", "procurement_operations",
                                          "operations", "system_owner")),
            name="route",
        ),
        CheckConstraint(
            "disposition_code IS NULL OR " + in_list(
                "disposition_code",
                ("resolved", "resubmission_requested", "escalated", "fallback_completed", "no_action_required"),
            ),
            name="disposition",
        ),
        CheckConstraint(
            "(task_status = 'Dispositioned') = (disposition_code IS NOT NULL AND dispositioned_at IS NOT NULL "
            "AND dispositioned_by_user_id IS NOT NULL)",
            name="disposition_pair",
        ),
        CheckConstraint("NOT supplier_visible OR supplier_safe_action_text IS NOT NULL", name="supplier_text"),
        Index("ix_review_tasks_case_status", "case_id", "task_status"),
        Index("ix_review_tasks_owner_status", "owner_user_id", "task_status"),
        Index("ix_review_tasks_route_status_due", "accountable_route", "task_status", "due_at"),
    )

    task_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    gate_id: Mapped[uuid.UUID] = fk("lifecycle_gates.gate_id")
    exception_id: Mapped[uuid.UUID | None] = fk("exception_reconciliations.exception_id", nullable=True)
    agent_action_id: Mapped[uuid.UUID | None] = fk("agent_actions.agent_action_id", nullable=True)
    review_type: Mapped[str] = mapped_column(String(30), nullable=False)
    task_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Open", server_default="Open")
    accountable_route: Mapped[str] = mapped_column(String(40), nullable=False)
    owner_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    required_action_text: Mapped[str] = mapped_column(String(500), nullable=False)
    supplier_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    supplier_safe_action_text: Mapped[str | None] = mapped_column(String(500))
    disposition_code: Mapped[str | None] = mapped_column(String(30))
    disposition_note: Mapped[str | None] = mapped_column(String(500))
    dispositioned_by_user_id: Mapped[uuid.UUID | None] = fk("user_accounts.user_id", nullable=True)
    dispositioned_at: Mapped[dt.datetime | None] = ts_col()
    due_at: Mapped[dt.datetime | None] = ts_col()
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class ItsmLink(Base):
    __tablename__ = "itsm_links"
    __table_args__ = (
        UniqueConstraint("case_id", "ticket_reference", name="uq_itsm_links_case_ticket"),
        CheckConstraint("ticket_kind IN ('onboarding', 'risk')", name="kind"),
        CheckConstraint("ticket_state IN ('Open', 'In Progress', 'Closed', 'Unknown')", name="state"),
        CheckConstraint("is_ticket_status_only = TRUE", name="status_only"),
    )

    itsm_link_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    integration_work_id: Mapped[uuid.UUID | None] = fk("integration_works.integration_work_id", nullable=True)
    agent_action_id: Mapped[uuid.UUID | None] = fk("agent_actions.agent_action_id", nullable=True)
    ticket_reference: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    ticket_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    ticket_state: Mapped[str] = mapped_column(String(20), nullable=False, default="Open", server_default="Open")
    is_ticket_status_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    state_observed_at: Mapped[dt.datetime] = ts_col(now=True)
    last_update_summary: Mapped[str | None] = mapped_column(String(300))
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()


class NotificationDelivery(Base):
    __tablename__ = "notification_deliveries"
    __table_args__ = (
        CheckConstraint("channel IN ('portal_inbox', 'email', 'messaging', 'sms')", name="channel"),
        CheckConstraint(
            in_list("delivery_status", ("Queued", "Sent", "Delivered", "Failed", "Suppressed")), name="status"
        ),
        CheckConstraint("delivery_status <> 'Failed' OR failure_reason IS NOT NULL", name="failed_followup"),
        Index("ix_notification_deliveries_case", "case_id", "queued_at"),
        Index("ix_notification_deliveries_status", "delivery_status", "queued_at"),
    )

    delivery_id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = fk("onboarding_cases.case_id")
    recipient_user_id: Mapped[uuid.UUID] = fk("user_accounts.user_id")
    agent_action_id: Mapped[uuid.UUID | None] = fk("agent_actions.agent_action_id", nullable=True)
    integration_work_id: Mapped[uuid.UUID | None] = fk("integration_works.integration_work_id", nullable=True)
    template_key: Mapped[str] = mapped_column(
        String(80), ForeignKey("supplier_message_templates.template_key"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    delivery_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Queued", server_default="Queued")
    consent_reference: Mapped[str | None] = mapped_column(String(160))
    return_link_path: Mapped[str] = mapped_column(String(300), nullable=False)
    provider_reference: Mapped[str | None] = mapped_column(String(160))
    failure_reason: Mapped[str | None] = mapped_column(String(300))
    followup_task_id: Mapped[uuid.UUID | None] = fk("review_tasks.task_id", nullable=True)
    queued_at: Mapped[dt.datetime] = ts_col(now=True)
    sent_at: Mapped[dt.datetime | None] = ts_col()
    delivered_at: Mapped[dt.datetime | None] = ts_col()
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[dt.datetime] = created_at_col()
    updated_at: Mapped[dt.datetime] = updated_at_col()
