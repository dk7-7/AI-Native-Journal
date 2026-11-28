"""add agent_pending_actions table and content.publish_when_approved

Revision ID: 0011_agent_pending_actions
Revises: 0010_agent_runs
Create Date: 2026-11-27
"""

from alembic import op
import sqlalchemy as sa


revision = "0011_agent_pending_actions"
down_revision = "0010_agent_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_tables = set(insp.get_table_names())

    content_cols = {c["name"] for c in insp.get_columns("content")}
    if "publish_when_approved" not in content_cols:
        op.add_column(
            "content",
            sa.Column(
                "publish_when_approved",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
        )

    if "agent_pending_actions" not in existing_tables:
        op.create_table(
            "agent_pending_actions",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column(
                "run_id",
                sa.String(length=36),
                sa.ForeignKey("agent_runs.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "user_id",
                sa.String(length=36),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("action", sa.String(length=16), nullable=False),
            sa.Column(
                "content_id",
                sa.String(length=36),
                sa.ForeignKey("content.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("content_title", sa.String(length=255), nullable=False),
            sa.Column(
                "content_snapshot_hash",
                sa.String(length=64),
                nullable=False,
                server_default="",
            ),
            sa.Column(
                "publish_when_approved",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("false"),
            ),
            sa.Column(
                "status",
                sa.String(length=32),
                nullable=False,
                server_default="awaiting_confirmation",
            ),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_agent_pending_actions_run_id", "agent_pending_actions", ["run_id"])
        op.create_index("ix_agent_pending_actions_user_id", "agent_pending_actions", ["user_id"])
        op.create_index(
            "ix_agent_pending_actions_content_id", "agent_pending_actions", ["content_id"]
        )
        if bind.dialect.name == "postgresql":
            op.execute(sa.text("ALTER TABLE agent_pending_actions ENABLE ROW LEVEL SECURITY"))


def downgrade() -> None:
    op.drop_table("agent_pending_actions")
    op.drop_column("content", "publish_when_approved")
