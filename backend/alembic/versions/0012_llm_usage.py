"""add llm_usage table for token, cost, latency, and budget tracking

Revision ID: 0012_llm_usage
Revises: 0011_agent_pending_actions
Create Date: 2026-11-27
"""

from alembic import op
import sqlalchemy as sa


revision = "0012_llm_usage"
down_revision = "0011_agent_pending_actions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())
    if "llm_usage" not in existing_tables:
        op.create_table(
            "llm_usage",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("feature", sa.String(length=40), nullable=False),
            sa.Column("model", sa.String(length=80), nullable=False),
            sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("thinking_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("cached_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0"),
            sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="ok"),
            sa.Column("user_id", sa.String(length=36), nullable=True),
            sa.Column("trace_id", sa.String(length=64), nullable=True),
            sa.Column("agent_run_id", sa.String(length=36), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
        )
        op.create_index("ix_llm_usage_feature", "llm_usage", ["feature"])
        op.create_index("ix_llm_usage_model", "llm_usage", ["model"])
        op.create_index("ix_llm_usage_user_id", "llm_usage", ["user_id"])
        op.create_index("ix_llm_usage_created_at", "llm_usage", ["created_at"])
        if bind.dialect.name == "postgresql":
            op.execute(sa.text("ALTER TABLE llm_usage ENABLE ROW LEVEL SECURITY"))


def downgrade() -> None:
    op.drop_table("llm_usage")
