"""seed reference data (policy keys, field catalogue, templates, report measures)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa

from app.seed_data.reference_data import FIELD_DEFINITIONS, MESSAGE_TEMPLATES, POLICIES, REPORT_MEASURES

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def _insert_if_absent(bind, table: str, key_col: str, row: dict) -> None:
    # VALUES + ON CONFLICT lets PostgreSQL infer each parameter type from its target column
    # (a bare SELECT $1 is typed text and clashes with varchar). key_col is the primary key.
    cols = ", ".join(row)
    params = ", ".join(f":{c}" for c in row)
    bind.execute(
        sa.text(f"INSERT INTO {table} ({cols}) VALUES ({params}) ON CONFLICT ({key_col}) DO NOTHING"),
        row,
    )


def upgrade() -> None:
    bind = op.get_bind()
    for key, domain, description, value, status, owner, source in POLICIES:
        _insert_if_absent(bind, "policy_references", "policy_key", dict(
            policy_key=key, policy_domain=domain, description=description, value_text=value,
            value_status=status, decision_owner=owner, source_reference=source))
    for key, label, required, classification, order in FIELD_DEFINITIONS:
        _insert_if_absent(bind, "registration_field_definitions", "field_key", dict(
            field_key=key, label=label, is_required=required, classification=classification, display_order=order))
    for tkey, scope, hold, subject, body, action in MESSAGE_TEMPLATES:
        _insert_if_absent(bind, "supplier_message_templates", "template_key", dict(
            template_key=tkey, channel_scope=scope, hold_reason_code=hold, subject_text=subject,
            body_text=body, requested_action_text=action))
    for mkey, name, definition, entities, owner in REPORT_MEASURES:
        _insert_if_absent(bind, "report_measure_definitions", "measure_key", dict(
            measure_key=mkey, measure_name=name, definition_text=definition, source_entities=entities,
            definition_owner=owner))


def downgrade() -> None:
    bind = op.get_bind()
    for table, col, rows in (
        ("report_measure_definitions", "measure_key", [r[0] for r in REPORT_MEASURES]),
        ("supplier_message_templates", "template_key", [r[0] for r in MESSAGE_TEMPLATES]),
        ("registration_field_definitions", "field_key", [r[0] for r in FIELD_DEFINITIONS]),
        ("policy_references", "policy_key", [r[0] for r in POLICIES]),
    ):
        for key in rows:
            bind.execute(sa.text(f"DELETE FROM {table} WHERE {col} = :k"), {"k": key})
