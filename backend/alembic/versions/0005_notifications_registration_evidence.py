"""notifications registration evidence

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('registration_submissions',
    sa.Column('submission_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('sequence_number', sa.Integer(), nullable=False),
    sa.Column('submission_kind', sa.String(length=20), nullable=False),
    sa.Column('submitted_by_user_id', sa.Uuid(), nullable=False),
    sa.Column('prior_submission_id', sa.Uuid(), nullable=True),
    sa.Column('legal_entity_name', sa.String(length=300), nullable=False),
    sa.Column('tax_identifier', sa.String(length=60), nullable=False),
    sa.Column('country_code', sa.CHAR(length=2), nullable=False),
    sa.Column('correction_reason_code', sa.String(length=40), nullable=True),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('submitted_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("(submission_kind = 'initial') = (prior_submission_id IS NULL)", name=op.f('ck_registration_submissions_prior')),
    sa.CheckConstraint("submission_kind IN ('initial', 'correction', 'resubmission')", name=op.f('ck_registration_submissions_kind')),
    sa.CheckConstraint('sequence_number >= 1', name=op.f('ck_registration_submissions_seq')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_registration_submissions_case_id')),
    sa.ForeignKeyConstraint(['prior_submission_id'], ['registration_submissions.submission_id'], name=op.f('fk_registration_submissions_prior_submission_id')),
    sa.ForeignKeyConstraint(['submitted_by_user_id'], ['user_accounts.user_id'], name=op.f('fk_registration_submissions_submitted_by_user_id')),
    sa.PrimaryKeyConstraint('submission_id', name=op.f('pk_registration_submissions')),
    sa.UniqueConstraint('case_id', 'sequence_number', name='uq_registration_submissions_case_seq')
    )
    with op.batch_alter_table('registration_submissions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_registration_submissions_case_id'), ['case_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_registration_submissions_prior_submission_id'), ['prior_submission_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_registration_submissions_submitted_by_user_id'), ['submitted_by_user_id'], unique=False)

    op.create_table('information_items',
    sa.Column('information_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('field_key', sa.String(length=80), nullable=False),
    sa.Column('information_state', sa.String(length=30), nullable=False),
    sa.Column('value_text', sa.String(length=1000), nullable=True),
    sa.Column('source_type', sa.String(length=30), nullable=False),
    sa.Column('source_reference', sa.String(length=300), nullable=False),
    sa.Column('source_purpose', sa.String(length=200), nullable=True),
    sa.Column('classification', sa.String(length=30), server_default='Confidential', nullable=False),
    sa.Column('supersedes_information_id', sa.Uuid(), nullable=True),
    sa.Column('submission_id', sa.Uuid(), nullable=True),
    sa.Column('agent_action_id', sa.Uuid(), nullable=True),
    sa.Column('actor_user_id', sa.Uuid(), nullable=True),
    sa.Column('satisfies_required_field', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('state_reason', sa.String(length=300), nullable=True),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('captured_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("NOT satisfies_required_field OR information_state IN ('supplier_confirmed', 'corrected', 'verified', 'authoritative')", name=op.f('ck_information_items_satisfies')),
    sa.CheckConstraint("classification IN ('Restricted', 'Confidential', 'Internal', 'Supplier-visible permitted')", name=op.f('ck_information_items_class')),
    sa.CheckConstraint("information_state <> 'authoritative' OR source_type IN ('supplier_lifecycle', 'mdg', 'accountable_reviewer')", name=op.f('ck_information_items_authoritative_source')),
    sa.CheckConstraint("information_state <> 'proposed' OR agent_action_id IS NOT NULL", name=op.f('ck_information_items_proposed_by_agent')),
    sa.CheckConstraint("information_state <> 'supplier_confirmed' OR actor_user_id IS NOT NULL", name=op.f('ck_information_items_confirmed_by_supplier')),
    sa.CheckConstraint("information_state IN ('proposed', 'supplier_submitted', 'supplier_confirmed', 'corrected', 'verified', 'authoritative')", name=op.f('ck_information_items_state')),
    sa.CheckConstraint("source_type <> 'official_source' OR source_purpose IS NOT NULL", name=op.f('ck_information_items_official_purpose')),
    sa.CheckConstraint("source_type IN ('supplier_entry', 'uploaded_document', 'official_source', 'supplier_lifecycle', 'mdg', 'accountable_reviewer')", name=op.f('ck_information_items_source_type')),
    sa.ForeignKeyConstraint(['actor_user_id'], ['user_accounts.user_id'], name=op.f('fk_information_items_actor_user_id')),
    sa.ForeignKeyConstraint(['agent_action_id'], ['agent_actions.agent_action_id'], name=op.f('fk_information_items_agent_action_id')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_information_items_case_id')),
    sa.ForeignKeyConstraint(['field_key'], ['registration_field_definitions.field_key'], name=op.f('fk_information_items_field_key')),
    sa.ForeignKeyConstraint(['submission_id'], ['registration_submissions.submission_id'], name=op.f('fk_information_items_submission_id')),
    sa.ForeignKeyConstraint(['supersedes_information_id'], ['information_items.information_id'], name=op.f('fk_information_items_supersedes_information_id')),
    sa.PrimaryKeyConstraint('information_id', name=op.f('pk_information_items'))
    )
    with op.batch_alter_table('information_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_information_items_actor_user_id'), ['actor_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_information_items_agent_action_id'), ['agent_action_id'], unique=False)
        batch_op.create_index('ix_information_items_case_field', ['case_id', 'field_key', 'captured_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_information_items_case_id'), ['case_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_information_items_field_key'), ['field_key'], unique=False)
        batch_op.create_index('ix_information_items_state', ['case_id', 'information_state'], unique=False)
        batch_op.create_index(batch_op.f('ix_information_items_submission_id'), ['submission_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_information_items_supersedes_information_id'), ['supersedes_information_id'], unique=False)

    op.create_table('evidence_references',
    sa.Column('evidence_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('information_id', sa.Uuid(), nullable=True),
    sa.Column('gate_id', sa.Uuid(), nullable=True),
    sa.Column('agent_action_id', sa.Uuid(), nullable=True),
    sa.Column('uploaded_by_user_id', sa.Uuid(), nullable=True),
    sa.Column('evidence_type', sa.String(length=30), nullable=False),
    sa.Column('original_file_name', sa.String(length=255), nullable=True),
    sa.Column('media_type', sa.String(length=100), nullable=True),
    sa.Column('size_bytes', sa.Integer(), nullable=True),
    sa.Column('source_reference', sa.String(length=300), nullable=False),
    sa.Column('source_name', sa.String(length=120), nullable=True),
    sa.Column('source_purpose', sa.String(length=200), nullable=True),
    sa.Column('integrity_reference', sa.CHAR(length=64), nullable=True),
    sa.Column('content_location_ref', sa.String(length=300), nullable=True),
    sa.Column('classification', sa.String(length=30), server_default='Confidential', nullable=False),
    sa.Column('observed_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("classification IN ('Restricted', 'Confidential', 'Internal', 'Supplier-visible permitted')", name=op.f('ck_evidence_references_class')),
    sa.CheckConstraint("evidence_type IN ('uploaded_document', 'official_source_result', 'mdg_validation_result', 'supplier_lifecycle_result', 'kyc_source_result', 'reviewer_disposition_reference')", name=op.f('ck_evidence_references_type')),
    sa.CheckConstraint("evidence_type NOT IN ('official_source_result', 'kyc_source_result') OR (source_name IS NOT NULL AND source_purpose IS NOT NULL)", name=op.f('ck_evidence_references_official_purpose')),
    sa.CheckConstraint('size_bytes IS NULL OR size_bytes >= 0', name=op.f('ck_evidence_references_size')),
    sa.ForeignKeyConstraint(['agent_action_id'], ['agent_actions.agent_action_id'], name=op.f('fk_evidence_references_agent_action_id')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_evidence_references_case_id')),
    sa.ForeignKeyConstraint(['gate_id'], ['lifecycle_gates.gate_id'], name=op.f('fk_evidence_references_gate_id')),
    sa.ForeignKeyConstraint(['information_id'], ['information_items.information_id'], name=op.f('fk_evidence_references_information_id')),
    sa.ForeignKeyConstraint(['uploaded_by_user_id'], ['user_accounts.user_id'], name=op.f('fk_evidence_references_uploaded_by_user_id')),
    sa.PrimaryKeyConstraint('evidence_id', name=op.f('pk_evidence_references'))
    )
    with op.batch_alter_table('evidence_references', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_evidence_references_agent_action_id'), ['agent_action_id'], unique=False)
        batch_op.create_index('ix_evidence_references_case', ['case_id', 'observed_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_evidence_references_case_id'), ['case_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_evidence_references_gate_id'), ['gate_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_evidence_references_information_id'), ['information_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_evidence_references_uploaded_by_user_id'), ['uploaded_by_user_id'], unique=False)

    op.create_table('notification_deliveries',
    sa.Column('delivery_id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('recipient_user_id', sa.Uuid(), nullable=False),
    sa.Column('agent_action_id', sa.Uuid(), nullable=True),
    sa.Column('integration_work_id', sa.Uuid(), nullable=True),
    sa.Column('template_key', sa.String(length=80), nullable=False),
    sa.Column('channel', sa.String(length=20), nullable=False),
    sa.Column('delivery_status', sa.String(length=20), server_default='Queued', nullable=False),
    sa.Column('consent_reference', sa.String(length=160), nullable=True),
    sa.Column('return_link_path', sa.String(length=300), nullable=False),
    sa.Column('provider_reference', sa.String(length=160), nullable=True),
    sa.Column('failure_reason', sa.String(length=300), nullable=True),
    sa.Column('followup_task_id', sa.Uuid(), nullable=True),
    sa.Column('queued_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('delivered_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.CheckConstraint("channel IN ('portal_inbox', 'email', 'messaging', 'sms')", name=op.f('ck_notification_deliveries_channel')),
    sa.CheckConstraint("delivery_status <> 'Failed' OR failure_reason IS NOT NULL", name=op.f('ck_notification_deliveries_failed_followup')),
    sa.CheckConstraint("delivery_status IN ('Queued', 'Sent', 'Delivered', 'Failed', 'Suppressed')", name=op.f('ck_notification_deliveries_status')),
    sa.ForeignKeyConstraint(['agent_action_id'], ['agent_actions.agent_action_id'], name=op.f('fk_notification_deliveries_agent_action_id')),
    sa.ForeignKeyConstraint(['case_id'], ['onboarding_cases.case_id'], name=op.f('fk_notification_deliveries_case_id')),
    sa.ForeignKeyConstraint(['followup_task_id'], ['review_tasks.task_id'], name=op.f('fk_notification_deliveries_followup_task_id')),
    sa.ForeignKeyConstraint(['integration_work_id'], ['integration_works.integration_work_id'], name=op.f('fk_notification_deliveries_integration_work_id')),
    sa.ForeignKeyConstraint(['recipient_user_id'], ['user_accounts.user_id'], name=op.f('fk_notification_deliveries_recipient_user_id')),
    sa.ForeignKeyConstraint(['template_key'], ['supplier_message_templates.template_key'], name=op.f('fk_notification_deliveries_template_key')),
    sa.PrimaryKeyConstraint('delivery_id', name=op.f('pk_notification_deliveries'))
    )
    with op.batch_alter_table('notification_deliveries', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_notification_deliveries_agent_action_id'), ['agent_action_id'], unique=False)
        batch_op.create_index('ix_notification_deliveries_case', ['case_id', 'queued_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_notification_deliveries_case_id'), ['case_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_notification_deliveries_followup_task_id'), ['followup_task_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_notification_deliveries_integration_work_id'), ['integration_work_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_notification_deliveries_recipient_user_id'), ['recipient_user_id'], unique=False)
        batch_op.create_index('ix_notification_deliveries_status', ['delivery_status', 'queued_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_notification_deliveries_template_key'), ['template_key'], unique=False)


def downgrade() -> None:
    op.drop_table('notification_deliveries')
    op.drop_table('evidence_references')
    op.drop_table('information_items')
    op.drop_table('registration_submissions')
