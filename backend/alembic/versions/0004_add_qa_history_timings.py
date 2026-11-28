"""add timings json column to qa_history

Revision ID: 0004_add_qa_history_timings
Revises: 0003_add_auth_security_tables
Create Date: 2026-11-27
"""

from alembic import op
import sqlalchemy as sa


revision = "0004_add_qa_history_timings"
down_revision = "0003_add_auth_security_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = {c["name"] for c in sa.inspect(bind).get_columns("qa_history")}
    if "timings" not in existing:
        op.add_column("qa_history", sa.Column("timings", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("qa_history", "timings")
