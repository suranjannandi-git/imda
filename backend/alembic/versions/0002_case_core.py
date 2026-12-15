"""case core

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('onboarding_cases',
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('case_reference', sa.String(length=40), nullable=False),
    sa.Column('supplier_org_id', sa.Uuid(), nullable=False),
    sa.Column('case_status', sa.String(length=20), server_default='Open', nullable=False),
    sa.Column('current_stage', sa.String(length=40), server_default='Registration', nullable=False),
    sa.Column('hold_reason_code', sa.String(length=40), nullable=True),
    sa.Column('hold_explanation', sa.String(length=500), nullable=True),
    sa.Column('next_action_text', sa.String(length=500), nullable=True),
    sa.Column('next_action_owner_role', sa.String(length=40), nullable=True),
    sa.Column('next_action_owner_user_id', sa.Uuid(), nullable=True),
    sa.Column('exception_route_summary', sa.String(length=300), nullable=True),
    sa.Column('created_by_user_id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("case_status <> 'Held' OR hold_reason_code IS NOT NULL", name=op.f('ck_onboarding_cases_held_has_reason')),
    sa.CheckConstraint("case_status IN ('Open', 'Held', 'Withdrawn')", name=op.f('ck_onboarding_cases_status')),
    sa.CheckConstraint("current_stage IN ('Registration')", name=op.f('ck_onboarding_cases_stage')),
    sa.CheckConstraint("hold_reason_code IS NULL OR hold_reason_code IN ('duplicate_block', 'identity_conflict', 'tax_conflict', 'bank_discrepancy', 'missing_evidence', 'unconfirmed_proposals', 'kyc_pending', 'kyc_resubmit', 'source_unavailable', 'source_conflict', 'integration_uncertainty', 'finance_tax_open', 'compliance_risk_open')", name=op.f('ck_onboarding_cases_hold_reason')),
    sa.ForeignKeyConstraint(['created_by_user_id'], ['user_accounts.user_id'], name=op.f('fk_onboarding_cases_created_by_user_id')),
    sa.ForeignKeyConstraint(['next_action_owner_user_id'], ['user_accounts.user_id'], name=op.f('fk_onboarding_cases_next_action_owner_user_id')),
    sa.ForeignKeyConstraint(['supplier_org_id'], ['supplier_organizations.supplier_org_id'], name=op.f('fk_onboarding_cases_supplier_org_id')),
    sa.PrimaryKeyConstraint('case_id', name=op.f('pk_onboarding_cases')),
    sa.UniqueConstraint('case_reference', name='uq_onboarding_cases_reference')
    )
    with op.batch_alter_table('onboarding_cases', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_onboarding_cases_created_by_user_id'), ['created_by_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_onboarding_cases_hold_reason_code'), ['hold_reason_code'], unique=False)
        batch_op.create_index(batch_op.f('ix_onboarding_cases_next_action_owner_user_id'), ['next_action_owner_user_id'], unique=False)
        batch_op.create_index('ix_onboarding_cases_status_updated', ['case_status', 'updated_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_onboarding_cases_supplier_org_id'), ['supplier_org_id'], unique=False)

    op.create_table('case_correlations',
    sa.Column('correlation_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('supplier_reference', sa.String(length=40), nullable=False),
    sa.Column('supplier_lifecycle_reference', sa.String(length=120), nullable=True),
    sa.Column('itsm_ticket_reference', sa.String(length=120), nullable=True),
    sa.Column('master_data_reference', sa.String(length=120), nullable=True),
    sa.Column('vendor_code_reference', sa.String(length=120), nullable=True),
    sa.Column('reference_source_note', sa.String(length=300), nullable=True),
    sa.Column('correlation_status', sa.String(length=20), server_default='Partial', nullable=False),
    sa.Column('observed_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("correlation_status IN ('Partial', 'Matched', 'Mismatch')", name=op.f('ck_case_correlations_status')),
    sa.CheckConstraint('vendor_code_reference IS NULL OR master_data_reference IS NOT NULL', name=op.f('ck_case_correlations_no_portal_code')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_case_correlations_case_id')),
    sa.PrimaryKeyConstraint('correlation_id', name=op.f('pk_case_correlations')),
    sa.UniqueConstraint('case_id', name='uq_case_correlations_case')
    )
    with op.batch_alter_table('case_correlations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_case_correlations_case_id'), ['case_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_case_correlations_itsm_ticket_reference'), ['itsm_ticket_reference'], unique=False)
        batch_op.create_index(batch_op.f('ix_case_correlations_master_data_reference'), ['master_data_reference'], unique=False)
        batch_op.create_index(batch_op.f('ix_case_correlations_supplier_lifecycle_reference'), ['supplier_lifecycle_reference'], unique=False)
        batch_op.create_index(batch_op.f('ix_case_correlations_supplier_reference'), ['supplier_reference'], unique=False)

    op.create_table('case_participants',
    sa.Column('participant_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('participant_role', sa.String(length=40), nullable=False),
    sa.Column('participation_status', sa.String(length=20), server_default='Active', nullable=False),
    sa.Column('assigned_by_user_id', sa.Uuid(), nullable=False),
    sa.Column('assigned_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('starts_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('ends_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('revoked_by_user_id', sa.Uuid(), nullable=True),
    sa.Column('revocation_reason', sa.String(length=300), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("(participation_status = 'Revoked') = (revoked_at IS NOT NULL)", name=op.f('ck_case_participants_revoked_pair')),
    sa.CheckConstraint("participant_role IN ('supplier_user', 'procurement_coordinator', 'finance_tax_reviewer', 'compliance_risk_reviewer', 'operations_user', 'system_owner', 'audit_reviewer')", name=op.f('ck_case_participants_role')),
    sa.CheckConstraint("participation_status IN ('Active', 'Revoked', 'Expired')", name=op.f('ck_case_participants_status')),
    sa.CheckConstraint('ends_at IS NULL OR ends_at > starts_at', name=op.f('ck_case_participants_window')),
    sa.ForeignKeyConstraint(['assigned_by_user_id'], ['user_accounts.user_id'], name=op.f('fk_case_participants_assigned_by_user_id')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_case_participants_case_id')),
    sa.ForeignKeyConstraint(['revoked_by_user_id'], ['user_accounts.user_id'], name=op.f('fk_case_participants_revoked_by_user_id')),
    sa.ForeignKeyConstraint(['user_id'], ['user_accounts.user_id'], name=op.f('fk_case_participants_user_id')),
    sa.PrimaryKeyConstraint('participant_id', name=op.f('pk_case_participants')),
    sa.UniqueConstraint('case_id', 'user_id', 'participant_role', name='uq_case_participants_case_user_role')
    )
    with op.batch_alter_table('case_participants', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_case_participants_assigned_by_user_id'), ['assigned_by_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_case_participants_case_id'), ['case_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_case_participants_revoked_by_user_id'), ['revoked_by_user_id'], unique=False)
        batch_op.create_index('ix_case_participants_status_ends', ['participation_status', 'ends_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_case_participants_user_id'), ['user_id'], unique=False)

    op.create_table('lifecycle_gates',
    sa.Column('gate_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('gate_type', sa.String(length=30), nullable=False),
    sa.Column('gate_status', sa.String(length=30), server_default='Draft', nullable=False),
    sa.Column('accountable_owner', sa.String(length=120), nullable=False),
    sa.Column('authoritative_reference', sa.String(length=120), nullable=True),
    sa.Column('hold_reason_code', sa.String(length=40), nullable=True),
    sa.Column('hold_explanation', sa.String(length=500), nullable=True),
    sa.Column('outcome_recorded_by_type', sa.String(length=20), nullable=True),
    sa.Column('decided_by_user_id', sa.Uuid(), nullable=True),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("gate_status <> 'Validated' OR (decided_at IS NOT NULL AND outcome_recorded_by_type IN ('human', 'retained_system'))", name=op.f('ck_lifecycle_gates_validated_guard')),
    sa.CheckConstraint("gate_status NOT IN ('Validation Held', 'Resubmission Required') OR hold_reason_code IS NOT NULL", name=op.f('ck_lifecycle_gates_held_reason')),
    sa.CheckConstraint("gate_type <> 'registration' OR gate_status IN ('Draft', 'Submitted', 'Validation Held', 'Validated', 'Resubmission Required')", name=op.f('ck_lifecycle_gates_registration_status')),
    sa.CheckConstraint("gate_type IN ('registration')", name=op.f('ck_lifecycle_gates_type')),
    sa.CheckConstraint("hold_reason_code IS NULL OR hold_reason_code IN ('duplicate_block', 'identity_conflict', 'tax_conflict', 'bank_discrepancy', 'missing_evidence', 'unconfirmed_proposals', 'kyc_pending', 'kyc_resubmit', 'source_unavailable', 'source_conflict', 'integration_uncertainty', 'finance_tax_open', 'compliance_risk_open')", name=op.f('ck_lifecycle_gates_hold_reason_values')),
    sa.CheckConstraint("outcome_recorded_by_type IS NULL OR outcome_recorded_by_type IN ('supplier', 'human', 'retained_system')", name=op.f('ck_lifecycle_gates_recorded_by')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_lifecycle_gates_case_id')),
    sa.ForeignKeyConstraint(['decided_by_user_id'], ['user_accounts.user_id'], name=op.f('fk_lifecycle_gates_decided_by_user_id')),
    sa.PrimaryKeyConstraint('gate_id', name=op.f('pk_lifecycle_gates')),
    sa.UniqueConstraint('case_id', 'gate_type', name='uq_lifecycle_gates_case_type')
    )
    with op.batch_alter_table('lifecycle_gates', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_lifecycle_gates_case_id'), ['case_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_lifecycle_gates_decided_by_user_id'), ['decided_by_user_id'], unique=False)
        batch_op.create_index('ix_lifecycle_gates_status', ['gate_type', 'gate_status'], unique=False)


def downgrade() -> None:
    op.drop_table('lifecycle_gates')
    op.drop_table('case_participants')
    op.drop_table('case_correlations')
    op.drop_table('onboarding_cases')
