"""exceptions tasks itsm

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('exception_reconciliations',
    sa.Column('exception_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('integration_work_id', sa.Uuid(), nullable=True),
    sa.Column('agent_action_id', sa.Uuid(), nullable=True),
    sa.Column('exception_type', sa.String(length=30), nullable=False),
    sa.Column('failure_class', sa.String(length=20), nullable=False),
    sa.Column('boundary_type', sa.String(length=30), nullable=True),
    sa.Column('resolution_status', sa.String(length=20), server_default='Open', nullable=False),
    sa.Column('accountable_queue', sa.String(length=40), nullable=False),
    sa.Column('reconciliation_owner_user_id', sa.Uuid(), nullable=True),
    sa.Column('reconciliation_path', sa.String(length=500), nullable=False),
    sa.Column('disputed_facts_reference', sa.String(length=300), nullable=True),
    sa.Column('manual_fallback_reference', sa.String(length=300), nullable=True),
    sa.Column('escalation_reference', sa.String(length=300), nullable=True),
    sa.Column('resolution_summary', sa.String(length=500), nullable=True),
    sa.Column('resolved_by_type', sa.String(length=20), nullable=True),
    sa.Column('resolved_by_user_id', sa.Uuid(), nullable=True),
    sa.Column('raised_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('owner_assigned_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("(resolution_status = 'Resolved') = (resolved_at IS NOT NULL AND resolved_by_type IS NOT NULL)", name=op.f('ck_exception_reconciliations_resolved_pair')),
    sa.CheckConstraint("accountable_queue IN ('procurement_operations', 'finance_tax', 'compliance_risk', 'operations', 'system_owner')", name=op.f('ck_exception_reconciliations_queue')),
    sa.CheckConstraint("boundary_type IS NULL OR boundary_type IN ('supplier_lifecycle', 'mdg_vendor_master', 'itsm', 'official_sources', 'notification_provider')", name=op.f('ck_exception_reconciliations_boundary')),
    sa.CheckConstraint("exception_type IN ('timeout', 'conflict', 'unavailable', 'correlation_mismatch', 'delivery_failure', 'agent_low_confidence', 'agent_exception', 'ambiguous_non_idempotent')", name=op.f('ck_exception_reconciliations_type')),
    sa.CheckConstraint("failure_class IN ('validation', 'authorization', 'policy_gate', 'dependency', 'conflict', 'internal')", name=op.f('ck_exception_reconciliations_failure')),
    sa.CheckConstraint("resolution_status IN ('Open', 'Owner Assigned', 'Manual Fallback Active', 'Resolved')", name=op.f('ck_exception_reconciliations_status')),
    sa.CheckConstraint("resolved_by_type IS NULL OR resolved_by_type IN ('human', 'retained_system')", name=op.f('ck_exception_reconciliations_resolver_type')),
    sa.ForeignKeyConstraint(['agent_action_id'], ['agent_actions.agent_action_id'], name=op.f('fk_exception_reconciliations_agent_action_id')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_exception_reconciliations_case_id')),
    sa.ForeignKeyConstraint(['integration_work_id'], ['integration_works.integration_work_id'], name=op.f('fk_exception_reconciliations_integration_work_id')),
    sa.ForeignKeyConstraint(['reconciliation_owner_user_id'], ['user_accounts.user_id'], name=op.f('fk_exception_reconciliations_reconciliation_owner_user_id')),
    sa.ForeignKeyConstraint(['resolved_by_user_id'], ['user_accounts.user_id'], name=op.f('fk_exception_reconciliations_resolved_by_user_id')),
    sa.PrimaryKeyConstraint('exception_id', name=op.f('pk_exception_reconciliations'))
    )
    with op.batch_alter_table('exception_reconciliations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_exception_reconciliations_agent_action_id'), ['agent_action_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_exception_reconciliations_case_id'), ['case_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_exception_reconciliations_integration_work_id'), ['integration_work_id'], unique=False)
        batch_op.create_index('ix_exception_reconciliations_open', ['resolution_status', 'raised_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_exception_reconciliations_reconciliation_owner_user_id'), ['reconciliation_owner_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_exception_reconciliations_resolved_by_user_id'), ['resolved_by_user_id'], unique=False)

    op.create_table('itsm_links',
    sa.Column('itsm_link_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('integration_work_id', sa.Uuid(), nullable=True),
    sa.Column('agent_action_id', sa.Uuid(), nullable=True),
    sa.Column('ticket_reference', sa.String(length=120), nullable=False),
    sa.Column('ticket_kind', sa.String(length=20), nullable=False),
    sa.Column('ticket_state', sa.String(length=20), server_default='Open', nullable=False),
    sa.Column('is_ticket_status_only', sa.Boolean(), server_default=sa.true(), nullable=False),
    sa.Column('state_observed_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('last_update_summary', sa.String(length=300), nullable=True),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("ticket_kind IN ('onboarding', 'risk')", name=op.f('ck_itsm_links_kind')),
    sa.CheckConstraint("ticket_state IN ('Open', 'In Progress', 'Closed', 'Unknown')", name=op.f('ck_itsm_links_state')),
    sa.CheckConstraint('is_ticket_status_only = TRUE', name=op.f('ck_itsm_links_status_only')),
    sa.ForeignKeyConstraint(['agent_action_id'], ['agent_actions.agent_action_id'], name=op.f('fk_itsm_links_agent_action_id')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_itsm_links_case_id')),
    sa.ForeignKeyConstraint(['integration_work_id'], ['integration_works.integration_work_id'], name=op.f('fk_itsm_links_integration_work_id')),
    sa.PrimaryKeyConstraint('itsm_link_id', name=op.f('pk_itsm_links')),
    sa.UniqueConstraint('case_id', 'ticket_reference', name='uq_itsm_links_case_ticket')
    )
    with op.batch_alter_table('itsm_links', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_itsm_links_agent_action_id'), ['agent_action_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_itsm_links_case_id'), ['case_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_itsm_links_integration_work_id'), ['integration_work_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_itsm_links_ticket_reference'), ['ticket_reference'], unique=False)

    op.create_table('review_tasks',
    sa.Column('task_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('gate_id', sa.Uuid(), nullable=False),
    sa.Column('exception_id', sa.Uuid(), nullable=True),
    sa.Column('agent_action_id', sa.Uuid(), nullable=True),
    sa.Column('review_type', sa.String(length=30), nullable=False),
    sa.Column('task_status', sa.String(length=20), server_default='Open', nullable=False),
    sa.Column('accountable_route', sa.String(length=40), nullable=False),
    sa.Column('owner_user_id', sa.Uuid(), nullable=True),
    sa.Column('required_action_text', sa.String(length=500), nullable=False),
    sa.Column('supplier_visible', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('supplier_safe_action_text', sa.String(length=500), nullable=True),
    sa.Column('disposition_code', sa.String(length=30), nullable=True),
    sa.Column('disposition_note', sa.String(length=500), nullable=True),
    sa.Column('dispositioned_by_user_id', sa.Uuid(), nullable=True),
    sa.Column('dispositioned_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("(task_status = 'Dispositioned') = (disposition_code IS NOT NULL AND dispositioned_at IS NOT NULL AND dispositioned_by_user_id IS NOT NULL)", name=op.f('ck_review_tasks_disposition_pair')),
    sa.CheckConstraint("accountable_route IN ('finance_tax', 'compliance_risk', 'supplier', 'procurement_operations', 'operations', 'system_owner')", name=op.f('ck_review_tasks_route')),
    sa.CheckConstraint("disposition_code IS NULL OR disposition_code IN ('resolved', 'resubmission_requested', 'escalated', 'fallback_completed', 'no_action_required')", name=op.f('ck_review_tasks_disposition')),
    sa.CheckConstraint("review_type IN ('finance_tax_validation', 'compliance_risk_kyc_pending', 'supplier_correction', 'source_fallback', 'delivery_followup', 'reconciliation_followup')", name=op.f('ck_review_tasks_type')),
    sa.CheckConstraint("task_status IN ('Open', 'In Progress', 'Dispositioned', 'Cancelled')", name=op.f('ck_review_tasks_status')),
    sa.CheckConstraint('NOT supplier_visible OR supplier_safe_action_text IS NOT NULL', name=op.f('ck_review_tasks_supplier_text')),
    sa.ForeignKeyConstraint(['agent_action_id'], ['agent_actions.agent_action_id'], name=op.f('fk_review_tasks_agent_action_id')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_review_tasks_case_id')),
    sa.ForeignKeyConstraint(['dispositioned_by_user_id'], ['user_accounts.user_id'], name=op.f('fk_review_tasks_dispositioned_by_user_id')),
    sa.ForeignKeyConstraint(['exception_id'], ['exception_reconciliations.exception_id'], name=op.f('fk_review_tasks_exception_id')),
    sa.ForeignKeyConstraint(['gate_id'], ['lifecycle_gates.gate_id'], name=op.f('fk_review_tasks_gate_id')),
    sa.ForeignKeyConstraint(['owner_user_id'], ['user_accounts.user_id'], name=op.f('fk_review_tasks_owner_user_id')),
    sa.PrimaryKeyConstraint('task_id', name=op.f('pk_review_tasks'))
    )
    with op.batch_alter_table('review_tasks', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_review_tasks_agent_action_id'), ['agent_action_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_review_tasks_case_id'), ['case_id'], unique=False)
        batch_op.create_index('ix_review_tasks_case_status', ['case_id', 'task_status'], unique=False)
        batch_op.create_index(batch_op.f('ix_review_tasks_dispositioned_by_user_id'), ['dispositioned_by_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_review_tasks_exception_id'), ['exception_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_review_tasks_gate_id'), ['gate_id'], unique=False)
        batch_op.create_index('ix_review_tasks_owner_status', ['owner_user_id', 'task_status'], unique=False)
        batch_op.create_index(batch_op.f('ix_review_tasks_owner_user_id'), ['owner_user_id'], unique=False)
        batch_op.create_index('ix_review_tasks_route_status_due', ['accountable_route', 'task_status', 'due_at'], unique=False)


def downgrade() -> None:
    op.drop_table('review_tasks')
    op.drop_table('itsm_links')
    op.drop_table('exception_reconciliations')
