"""widen exception_reconciliations.resolution_status to fit 'Manual Fallback Active' (22 chars)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("exception_reconciliations") as batch_op:
        batch_op.alter_column(
            "resolution_status", existing_type=sa.String(length=20), type_=sa.String(length=30),
            existing_nullable=False, existing_server_default="Open")


def downgrade() -> None:
    # Intentionally a no-op: narrowing back to 20 characters would truncate or reject rows that hold
    # 'Manual Fallback Active', and the old width is the defect this revision fixes.
    pass
