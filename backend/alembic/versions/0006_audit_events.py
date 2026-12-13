"""audit events

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('audit_events',
    sa.Column('audit_event_id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=True),
    sa.Column('event_type', sa.String(length=60), nullable=False),
    sa.Column('severity', sa.String(length=10), server_default='info', nullable=False),
    sa.Column('entity_type', sa.String(length=40), nullable=False),
    sa.Column('entity_id', sa.String(length=64), nullable=True),
    sa.Column('actor_type', sa.String(length=20), nullable=False),
    sa.Column('actor_user_id', sa.Uuid(), nullable=True),
    sa.Column('agent_type', sa.String(length=20), nullable=True),
    sa.Column('outcome_class', sa.String(length=30), nullable=False),
    sa.Column('source_reference', sa.String(length=300), nullable=True),
    sa.Column('purpose', sa.String(length=200), nullable=True),
    sa.Column('prior_status', sa.String(length=40), nullable=True),
    sa.Column('resulting_status', sa.String(length=40), nullable=True),
    sa.Column('accountable_outcome', sa.String(length=200), nullable=True),
    sa.Column('override_or_escalation', sa.String(length=200), nullable=True),
    sa.Column('reason_reference', sa.String(length=300), nullable=True),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("(actor_type = 'agent') = (agent_type IS NOT NULL)", name=op.f('ck_audit_events_agent_pair')),
    sa.CheckConstraint("actor_type <> 'agent' OR outcome_class = 'agent_assistance'", name=op.f('ck_audit_events_agent_is_assistance')),
    sa.CheckConstraint("actor_type IN ('user', 'agent', 'retained_system', 'system')", name=op.f('ck_audit_events_actor_type')),
    sa.CheckConstraint("agent_type IS NULL OR agent_type IN ('orchestrator', 'prefill', 'kyc')", name=op.f('ck_audit_events_agent_type')),
    sa.CheckConstraint("outcome_class IN ('agent_assistance', 'accountable_human_outcome', 'retained_system_outcome', 'integration_event', 'security_event', 'system_event')", name=op.f('ck_audit_events_outcome_class')),
    sa.CheckConstraint("severity IN ('info', 'notice', 'warning', 'error', 'critical')", name=op.f('ck_audit_events_severity')),
    sa.ForeignKeyConstraint(['actor_user_id'], ['user_accounts.user_id'], name=op.f('fk_audit_events_actor_user_id')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_audit_events_case_id')),
    sa.PrimaryKeyConstraint('audit_event_id', name=op.f('pk_audit_events'))
    )
    with op.batch_alter_table('audit_events', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_audit_events_actor_user_id'), ['actor_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_audit_events_case_id'), ['case_id'], unique=False)
        batch_op.create_index('ix_audit_events_case_occurred', ['case_id', 'occurred_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_audit_events_correlation_id'), ['correlation_id'], unique=False)
        batch_op.create_index('ix_audit_events_entity', ['entity_type', 'entity_id'], unique=False)
        batch_op.create_index('ix_audit_events_type_occurred', ['event_type', 'occurred_at'], unique=False)


def downgrade() -> None:
    op.drop_table('audit_events')
