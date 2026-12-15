"""access and policy

Revision ID: 0001
Revises: 
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('policy_references',
    sa.Column('policy_key', sa.String(length=100), nullable=False),
    sa.Column('policy_domain', sa.String(length=40), nullable=False),
    sa.Column('description', sa.String(length=500), nullable=False),
    sa.Column('value_text', sa.String(length=500), nullable=True),
    sa.Column('value_status', sa.String(length=20), server_default='Open Decision', nullable=False),
    sa.Column('decision_owner', sa.String(length=120), nullable=False),
    sa.Column('source_reference', sa.String(length=120), nullable=False),
    sa.Column('policy_version', sa.Integer(), server_default='1', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("value_status = 'Open Decision' OR value_text IS NOT NULL", name=op.f('ck_policy_references_value')),
    sa.CheckConstraint("value_status IN ('Open Decision', 'Proposed Target', 'Ratified')", name=op.f('ck_policy_references_status')),
    sa.PrimaryKeyConstraint('policy_key', name=op.f('pk_policy_references'))
    )
    with op.batch_alter_table('policy_references', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_policy_references_policy_domain'), ['policy_domain'], unique=False)

    op.create_table('report_measure_definitions',
    sa.Column('measure_key', sa.String(length=60), nullable=False),
    sa.Column('measure_name', sa.String(length=120), nullable=False),
    sa.Column('definition_text', sa.String(length=800), nullable=False),
    sa.Column('source_entities', sa.String(length=300), nullable=False),
    sa.Column('target_status', sa.String(length=30), server_default='No approved target', nullable=False),
    sa.Column('definition_owner', sa.String(length=120), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("target_status IN ('No approved target', 'Target ratified')", name=op.f('ck_report_measure_definitions_target')),
    sa.PrimaryKeyConstraint('measure_key', name=op.f('pk_report_measure_definitions'))
    )

    op.create_table('supplier_message_templates',
    sa.Column('template_key', sa.String(length=80), nullable=False),
    sa.Column('channel_scope', sa.String(length=20), nullable=False),
    sa.Column('hold_reason_code', sa.String(length=40), nullable=True),
    sa.Column('subject_text', sa.String(length=200), nullable=False),
    sa.Column('body_text', sa.String(length=1000), nullable=False),
    sa.Column('requested_action_text', sa.String(length=500), nullable=True),
    sa.Column('contains_internal_detail', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('represents_approval', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('approval_status', sa.String(length=20), server_default='Proposed', nullable=False),
    sa.Column('approved_by_owner', sa.String(length=120), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("approval_status IN ('Proposed', 'Approved')", name=op.f('ck_supplier_message_templates_status')),
    sa.CheckConstraint("channel_scope IN ('any', 'portal_inbox', 'email', 'messaging', 'sms')", name=op.f('ck_supplier_message_templates_channel')),
    sa.CheckConstraint("hold_reason_code IS NULL OR hold_reason_code IN ('duplicate_block', 'identity_conflict', 'tax_conflict', 'bank_discrepancy', 'missing_evidence', 'unconfirmed_proposals', 'kyc_pending', 'kyc_resubmit', 'source_unavailable', 'source_conflict', 'integration_uncertainty', 'finance_tax_open', 'compliance_risk_open')", name=op.f('ck_supplier_message_templates_hold')),
    sa.CheckConstraint('NOT contains_internal_detail', name=op.f('ck_supplier_message_templates_no_internal')),
    sa.CheckConstraint('NOT represents_approval', name=op.f('ck_supplier_message_templates_no_approval')),
    sa.PrimaryKeyConstraint('template_key', name=op.f('pk_supplier_message_templates'))
    )
    with op.batch_alter_table('supplier_message_templates', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_supplier_message_templates_hold_reason_code'), ['hold_reason_code'], unique=False)

    op.create_table('supplier_organizations',
    sa.Column('supplier_org_id', sa.Uuid(), nullable=False),
    sa.Column('supplier_reference', sa.String(length=40), nullable=False),
    sa.Column('legal_entity_name', sa.String(length=300), nullable=False),
    sa.Column('tax_identifier', sa.String(length=60), nullable=True),
    sa.Column('country_code', sa.CHAR(length=2), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.PrimaryKeyConstraint('supplier_org_id', name=op.f('pk_supplier_organizations')),
    sa.UniqueConstraint('supplier_reference', name='uq_supplier_organizations_reference')
    )
    with op.batch_alter_table('supplier_organizations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_supplier_organizations_tax_identifier'), ['tax_identifier'], unique=False)

    op.create_table('registration_field_definitions',
    sa.Column('field_key', sa.String(length=80), nullable=False),
    sa.Column('label', sa.String(length=200), nullable=False),
    sa.Column('is_required', sa.Boolean(), nullable=False),
    sa.Column('classification', sa.String(length=30), nullable=False),
    sa.Column('display_order', sa.Integer(), nullable=False),
    sa.Column('definition_status', sa.String(length=20), server_default='Proposed', nullable=False),
    sa.Column('policy_key', sa.String(length=100), server_default='registration.field_definitions', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("classification IN ('Restricted', 'Confidential', 'Internal', 'Supplier-visible permitted')", name=op.f('ck_registration_field_definitions_class')),
    sa.CheckConstraint("definition_status IN ('Proposed', 'Ratified')", name=op.f('ck_registration_field_definitions_status')),
    sa.ForeignKeyConstraint(['policy_key'], ['policy_references.policy_key'], name=op.f('fk_registration_field_definitions_policy_key')),
    sa.PrimaryKeyConstraint('field_key', name=op.f('pk_registration_field_definitions'))
    )
    with op.batch_alter_table('registration_field_definitions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_registration_field_definitions_policy_key'), ['policy_key'], unique=False)

    op.create_table('user_accounts',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('login_name', sa.String(length=254), nullable=False),
    sa.Column('password_hash', sa.String(length=100), nullable=False),
    sa.Column('display_name', sa.String(length=200), nullable=False),
    sa.Column('user_type', sa.String(length=20), nullable=False),
    sa.Column('base_role', sa.String(length=40), nullable=False),
    sa.Column('supplier_org_id', sa.Uuid(), nullable=True),
    sa.Column('access_status', sa.String(length=20), server_default='Active', nullable=False),
    sa.Column('password_changed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("(user_type = 'supplier' AND base_role = 'supplier_user' AND supplier_org_id IS NOT NULL) OR (user_type = 'staff' AND base_role <> 'supplier_user' AND supplier_org_id IS NULL)", name=op.f('ck_user_accounts_supplier_link')),
    sa.CheckConstraint("access_status IN ('Active', 'Disabled')", name=op.f('ck_user_accounts_access_status')),
    sa.CheckConstraint("base_role IN ('supplier_user', 'procurement_coordinator', 'finance_tax_reviewer', 'compliance_risk_reviewer', 'operations_user', 'system_owner', 'audit_reviewer', 'administrator')", name=op.f('ck_user_accounts_base_role')),
    sa.CheckConstraint("user_type IN ('supplier', 'staff')", name=op.f('ck_user_accounts_user_type')),
    sa.ForeignKeyConstraint(['supplier_org_id'], ['supplier_organizations.supplier_org_id'], name=op.f('fk_user_accounts_supplier_org_id')),
    sa.PrimaryKeyConstraint('user_id', name=op.f('pk_user_accounts')),
    sa.UniqueConstraint('login_name', name='uq_user_accounts_login_name')
    )
    with op.batch_alter_table('user_accounts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_accounts_base_role'), ['base_role'], unique=False)
        batch_op.create_index(batch_op.f('ix_user_accounts_supplier_org_id'), ['supplier_org_id'], unique=False)

    op.create_table('login_attempts',
    sa.Column('attempt_id', sa.Uuid(), nullable=False),
    sa.Column('login_name_normalized', sa.String(length=254), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=True),
    sa.Column('source_ip_hash', sa.CHAR(length=64), nullable=False),
    sa.Column('succeeded', sa.Boolean(), nullable=False),
    sa.Column('correlation_id', sa.String(length=64), nullable=True),
    sa.Column('occurred_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['user_accounts.user_id'], name=op.f('fk_login_attempts_user_id')),
    sa.PrimaryKeyConstraint('attempt_id', name=op.f('pk_login_attempts'))
    )
    with op.batch_alter_table('login_attempts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_login_attempts_occurred_at'), ['occurred_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_login_attempts_user_id'), ['user_id'], unique=False)
        batch_op.create_index('ix_login_attempts_window', ['login_name_normalized', 'source_ip_hash', 'occurred_at'], unique=False)

    op.create_table('session_records',
    sa.Column('session_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('token_hash', sa.CHAR(length=64), nullable=False),
    sa.Column('issued_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_activity_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('revoked_reason', sa.String(length=40), nullable=True),
    sa.Column('revoked_by_user_id', sa.Uuid(), nullable=True),
    sa.Column('source_ip_hash', sa.CHAR(length=64), nullable=True),
    sa.Column('correlation_id', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("revoked_reason IS NULL OR revoked_reason IN ('logout', 'administrator_revocation', 'owner_revocation', 'inactivity', 'expiry', 'access_removed')", name=op.f('ck_session_records_revoked_reason')),
    sa.CheckConstraint('(revoked_at IS NULL) = (revoked_reason IS NULL)', name=op.f('ck_session_records_revocation_pair')),
    sa.ForeignKeyConstraint(['revoked_by_user_id'], ['user_accounts.user_id'], name=op.f('fk_session_records_revoked_by_user_id')),
    sa.ForeignKeyConstraint(['user_id'], ['user_accounts.user_id'], name=op.f('fk_session_records_user_id')),
    sa.PrimaryKeyConstraint('session_id', name=op.f('pk_session_records')),
    sa.UniqueConstraint('token_hash', name='uq_session_records_token_hash')
    )
    with op.batch_alter_table('session_records', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_session_records_expires_at'), ['expires_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_session_records_last_activity_at'), ['last_activity_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_session_records_revoked_by_user_id'), ['revoked_by_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_session_records_user_id'), ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_table('session_records')
    op.drop_table('login_attempts')
    op.drop_table('user_accounts')
    op.drop_table('registration_field_definitions')
    op.drop_table('supplier_organizations')
    op.drop_table('supplier_message_templates')
    op.drop_table('report_measure_definitions')
    op.drop_table('policy_references')
