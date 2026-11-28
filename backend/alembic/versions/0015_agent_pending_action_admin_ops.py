"""agent_pending_actions: nullable content_id, wider action, payload_json for admin ops

Revision ID: 0015_agent_pending_action_admin_ops
Revises: 0014_agent_isolation
Create Date: 2026-11-28
"""

from alembic import op
import sqlalchemy as sa

revision = "0015_admin_ops_actions"
down_revision = "0014_agent_isolation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("agent_pending_actions") as batch_op:
        batch_op.alter_column(
            "action",
            existing_type=sa.String(length=16),
            type_=sa.String(length=32),
            existing_nullable=False,
        )
        batch_op.alter_column(
            "content_id",
            existing_type=sa.String(length=36),
            nullable=True,
        )
        batch_op.add_column(sa.Column("payload_json", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("agent_pending_actions") as batch_op:
        batch_op.drop_column("payload_json")
        batch_op.alter_column(
            "content_id",
            existing_type=sa.String(length=36),
            nullable=False,
        )
        batch_op.alter_column(
            "action",
            existing_type=sa.String(length=32),
            type_=sa.String(length=16),
            existing_nullable=False,
        )
