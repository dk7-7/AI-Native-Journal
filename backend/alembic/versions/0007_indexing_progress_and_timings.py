"""add indexing progress, stage, chunk counters, and index_timings to documents

Revision ID: 0007_indexing_progress
Revises: 0006_supabase_jsonb_rls
Create Date: 2026-11-27
"""

from alembic import op
import sqlalchemy as sa


revision = "0007_indexing_progress"
down_revision = "0006_supabase_jsonb_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = {c["name"] for c in sa.inspect(bind).get_columns("documents")}
    if "index_stage" not in existing:
        op.add_column("documents", sa.Column("index_stage", sa.String(length=32), nullable=True))
    if "index_progress" not in existing:
        op.add_column("documents", sa.Column("index_progress", sa.Integer(), nullable=False, server_default="0"))
    if "chunks_done" not in existing:
        op.add_column("documents", sa.Column("chunks_done", sa.Integer(), nullable=False, server_default="0"))
    if "chunks_total" not in existing:
        op.add_column("documents", sa.Column("chunks_total", sa.Integer(), nullable=False, server_default="0"))
    if "index_timings" not in existing:
        op.add_column("documents", sa.Column("index_timings", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("documents", "index_timings")
    op.drop_column("documents", "chunks_total")
    op.drop_column("documents", "chunks_done")
    op.drop_column("documents", "index_progress")
    op.drop_column("documents", "index_stage")
