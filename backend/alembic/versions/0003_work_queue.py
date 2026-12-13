"""work queue

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('agent_actions',
    sa.Column('agent_action_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('agent_type', sa.String(length=20), nullable=False),
    sa.Column('action_type', sa.String(length=40), nullable=False),
    sa.Column('output_class', sa.String(length=20), nullable=False),
    sa.Column('action_status', sa.String(length=30), server_default='Completed', nullable=False),
    sa.Column('outcome_status', sa.String(length=20), nullable=True),
    sa.Column('explanation_reference', sa.String(length=300), nullable=False),
    sa.Column('confidence_flag', sa.String(length=20), nullable=True),
    sa.Column('advances_gate', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('intervention_owner_role', sa.String(length=40), nullable=True),
    sa.Column('intervention_action', sa.String(length=300), nullable=True),
    sa.Column('intervention_disposition', sa.String(length=300), nullable=True),
    sa.Column('override_of_agent_action_id', sa.Uuid(), nullable=True),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("(agent_type = 'orchestrator' AND action_type IN ('route_task', 'itsm_create_or_update', 'notification_dispatch', 'escalation', 'manual_fallback_start')) OR (agent_type = 'prefill' AND action_type = 'prefill_proposal') OR (agent_type = 'kyc' AND action_type = 'official_source_check')", name=op.f('ck_agent_actions_agent_action_pair')),
    sa.CheckConstraint("NOT (agent_type = 'kyc' AND action_status = 'Completed') OR outcome_status IS NOT NULL", name=op.f('ck_agent_actions_kyc_completed')),
    sa.CheckConstraint("action_status = 'Completed' OR (intervention_owner_role IS NOT NULL AND intervention_action IS NOT NULL)", name=op.f('ck_agent_actions_exception_routes')),
    sa.CheckConstraint("action_status IN ('Completed', 'Failed', 'Source Unavailable', 'Source Conflict', 'Low Confidence')", name=op.f('ck_agent_actions_status')),
    sa.CheckConstraint("action_type IN ('route_task', 'itsm_create_or_update', 'notification_dispatch', 'escalation', 'manual_fallback_start', 'prefill_proposal', 'official_source_check')", name=op.f('ck_agent_actions_action_type')),
    sa.CheckConstraint("agent_type IN ('orchestrator', 'prefill', 'kyc')", name=op.f('ck_agent_actions_agent_type')),
    sa.CheckConstraint("confidence_flag IS NULL OR confidence_flag IN ('Low', 'Not Assessed')", name=op.f('ck_agent_actions_confidence')),
    sa.CheckConstraint("intervention_owner_role IS NULL OR intervention_owner_role IN ('procurement_coordinator', 'finance_tax_reviewer', 'compliance_risk_reviewer', 'operations_user', 'system_owner')", name=op.f('ck_agent_actions_intervention_role')),
    sa.CheckConstraint("outcome_status IS NULL OR (agent_type = 'kyc' AND outcome_status IN ('Approve', 'Resubmit', 'Pending'))", name=op.f('ck_agent_actions_outcome')),
    sa.CheckConstraint("output_class IN ('proposal', 'check', 'recommendation', 'routing_action', 'communication', 'escalation')", name=op.f('ck_agent_actions_output_class')),
    sa.CheckConstraint('advances_gate = FALSE', name=op.f('ck_agent_actions_never_advances_gate')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_agent_actions_case_id')),
    sa.ForeignKeyConstraint(['override_of_agent_action_id'], ['agent_actions.agent_action_id'], name=op.f('fk_agent_actions_override_of_agent_action_id')),
    sa.PrimaryKeyConstraint('agent_action_id', name=op.f('pk_agent_actions'))
    )
    with op.batch_alter_table('agent_actions', schema=None) as batch_op:
        batch_op.create_index('ix_agent_actions_agent_status', ['agent_type', 'action_status'], unique=False)
        batch_op.create_index(batch_op.f('ix_agent_actions_case_id'), ['case_id'], unique=False)
        batch_op.create_index('ix_agent_actions_case_occurred', ['case_id', 'occurred_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_agent_actions_correlation_id'), ['correlation_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_agent_actions_override_of_agent_action_id'), ['override_of_agent_action_id'], unique=False)

    op.create_table('integration_works',
    sa.Column('integration_work_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('boundary_type', sa.String(length=30), nullable=False),
    sa.Column('work_type', sa.String(length=40), nullable=False),
    sa.Column('work_status', sa.String(length=30), server_default='Queued', nullable=False),
    sa.Column('initiating_component', sa.String(length=40), nullable=False),
    sa.Column('agent_action_id', sa.Uuid(), nullable=True),
    sa.Column('authoritative_owner', sa.String(length=120), nullable=False),
    sa.Column('external_reference', sa.String(length=160), nullable=True),
    sa.Column('request_summary_reference', sa.String(length=300), nullable=True),
    sa.Column('response_summary_reference', sa.String(length=300), nullable=True),
    sa.Column('requested_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('request_sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('response_received_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('outcome_summary', sa.String(length=500), nullable=True),
    sa.Column('failure_class', sa.String(length=20), nullable=True),
    sa.Column('is_idempotent', sa.Boolean(), server_default=sa.true(), nullable=False),
    sa.Column('attempt_count', sa.Integer(), server_default='0', nullable=False),
    sa.Column('max_attempts', sa.Integer(), server_default='1', nullable=False),
    sa.Column('next_attempt_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('claimed_by', sa.String(length=80), nullable=True),
    sa.Column('claimed_until', sa.DateTime(timezone=True), nullable=True),
    sa.Column('manual_fallback_status', sa.String(length=20), server_default='None', nullable=False),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("(boundary_type = 'supplier_lifecycle' AND work_type = 'supplier_lifecycle_sync') OR (boundary_type = 'mdg_vendor_master' AND work_type = 'mdg_validation_request') OR (boundary_type = 'itsm' AND work_type = 'itsm_create_or_update') OR (boundary_type = 'official_sources' AND work_type IN ('official_source_prefill', 'official_source_kyc_check')) OR (boundary_type = 'notification_provider' AND work_type = 'notification_dispatch')", name=op.f('ck_integration_works_boundary_work')),
    sa.CheckConstraint("boundary_type IN ('supplier_lifecycle', 'mdg_vendor_master', 'itsm', 'official_sources', 'notification_provider')", name=op.f('ck_integration_works_boundary')),
    sa.CheckConstraint("failure_class IS NULL OR failure_class IN ('validation', 'authorization', 'policy_gate', 'dependency', 'conflict', 'internal')", name=op.f('ck_integration_works_failure_class')),
    sa.CheckConstraint("initiating_component IN ('case_lifecycle', 'supplier_profile_evidence', 'routed_tasks', 'orchestrator_agent', 'prefill_agent', 'kyc_agent')", name=op.f('ck_integration_works_initiator')),
    sa.CheckConstraint("manual_fallback_status IN ('None', 'Requested', 'Active', 'Completed')", name=op.f('ck_integration_works_fallback')),
    sa.CheckConstraint("work_status IN ('Queued', 'In Progress', 'Succeeded', 'Failed', 'Timed Out', 'Conflict', 'Retry Scheduled', 'Needs Reconciliation', 'Manual Fallback')", name=op.f('ck_integration_works_status')),
    sa.CheckConstraint("work_status NOT IN ('Failed', 'Timed Out', 'Conflict', 'Needs Reconciliation') OR failure_class IS NOT NULL", name=op.f('ck_integration_works_failure_has_class')),
    sa.CheckConstraint("work_type IN ('supplier_lifecycle_sync', 'mdg_validation_request', 'itsm_create_or_update', 'official_source_prefill', 'official_source_kyc_check', 'notification_dispatch')", name=op.f('ck_integration_works_work_type')),
    sa.CheckConstraint('attempt_count >= 0 AND max_attempts >= 1', name=op.f('ck_integration_works_attempts')),
    sa.CheckConstraint('is_idempotent OR max_attempts = 1', name=op.f('ck_integration_works_non_idempotent_single')),
    sa.ForeignKeyConstraint(['agent_action_id'], ['agent_actions.agent_action_id'], name=op.f('fk_integration_works_agent_action_id')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_integration_works_case_id')),
    sa.PrimaryKeyConstraint('integration_work_id', name=op.f('pk_integration_works'))
    )
    with op.batch_alter_table('integration_works', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_integration_works_agent_action_id'), ['agent_action_id'], unique=False)
        batch_op.create_index('ix_integration_works_boundary_status', ['boundary_type', 'work_status'], unique=False)
        batch_op.create_index(batch_op.f('ix_integration_works_case_id'), ['case_id'], unique=False)
        batch_op.create_index('ix_integration_works_case_requested', ['case_id', 'requested_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_integration_works_correlation_id'), ['correlation_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_integration_works_external_reference'), ['external_reference'], unique=False)
        batch_op.create_index('ix_integration_works_queue', ['work_status', 'next_attempt_at'], unique=False)

    op.create_table('idempotency_records',
    sa.Column('idempotency_id', sa.Uuid(), nullable=False),
    sa.Column('operation_scope', sa.String(length=60), nullable=False),
    sa.Column('idempotency_key_hash', sa.String(length=64), nullable=False),
    sa.Column('request_fingerprint', sa.String(length=64), nullable=False),
    sa.Column('requested_by_user_id', sa.Uuid(), nullable=True),
    sa.Column('case_id', sa.Uuid(), nullable=True),
    sa.Column('integration_work_id', sa.Uuid(), nullable=True),
    sa.Column('completion_status', sa.String(length=20), server_default='In Progress', nullable=False),
    sa.Column('response_status_code', sa.Integer(), nullable=True),
    sa.Column('result_reference', sa.String(length=160), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('retention_policy_key', sa.String(length=100), server_default='idempotency.retention', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("completion_status IN ('In Progress', 'Completed', 'Failed')", name=op.f('ck_idempotency_records_status')),
    sa.CheckConstraint("operation_scope IN ('case_create', 'registration_submit', 'registration_resubmit', 'information_confirm', 'validation_request', 'kyc_check_request', 'notification_dispatch', 'itsm_sync', 'review_task_disposition')", name=op.f('ck_idempotency_records_scope')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_idempotency_records_case_id')),
    sa.ForeignKeyConstraint(['integration_work_id'], ['integration_works.integration_work_id'], name=op.f('fk_idempotency_records_integration_work_id')),
    sa.ForeignKeyConstraint(['requested_by_user_id'], ['user_accounts.user_id'], name=op.f('fk_idempotency_records_requested_by_user_id')),
    sa.ForeignKeyConstraint(['retention_policy_key'], ['policy_references.policy_key'], name=op.f('fk_idempotency_records_retention_policy_key')),
    sa.PrimaryKeyConstraint('idempotency_id', name=op.f('pk_idempotency_records')),
    sa.UniqueConstraint('operation_scope', 'idempotency_key_hash', name='uq_idempotency_records_scope_key')
    )
    with op.batch_alter_table('idempotency_records', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_idempotency_records_case_id'), ['case_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_idempotency_records_expires_at'), ['expires_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_idempotency_records_integration_work_id'), ['integration_work_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_idempotency_records_requested_by_user_id'), ['requested_by_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_idempotency_records_retention_policy_key'), ['retention_policy_key'], unique=False)


def downgrade() -> None:
    op.drop_table('idempotency_records')
    op.drop_table('integration_works')
    op.drop_table('agent_actions')
