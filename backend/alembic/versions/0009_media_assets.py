"""add media_assets table with pgvector HNSW and tsvector GIN indexes

Revision ID: 0009_media_assets
Revises: 0008_chunk_unique_constraint
Create Date: 2026-11-27
"""

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql


revision = "0009_media_assets"
down_revision = "0008_chunk_unique_constraint"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing_tables = set(sa.inspect(bind).get_table_names())
    if "media_assets" not in existing_tables:
        op.create_table(
            "media_assets",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column(
                "owner_id",
                sa.String(length=36),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("kind", sa.String(length=16), nullable=False, server_default="image"),
            sa.Column("filename", sa.String(length=255), nullable=False),
            sa.Column("mime_type", sa.String(length=120), nullable=False),
            sa.Column("file_size", sa.Integer(), nullable=False),
            sa.Column("storage_path", sa.String(length=500), nullable=False),
            sa.Column("thumbnail_path", sa.String(length=500), nullable=True),
            sa.Column("width", sa.Integer(), nullable=True),
            sa.Column("height", sa.Integer(), nullable=True),
            sa.Column("exif", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("dominant_colors", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("ai_description", sa.Text(), nullable=True),
            sa.Column("ai_category", sa.String(length=120), nullable=True),
            sa.Column("ai_tags", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("ai_objects", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("visual_context", sa.Text(), nullable=True),
            sa.Column("alt_text", sa.String(length=200), nullable=True),
            sa.Column("ocr_text", sa.Text(), nullable=True),
            sa.Column(
                "analysis_status",
                sa.String(length=32),
                nullable=False,
                server_default="pending",
            ),
            sa.Column("analysis_error", sa.Text(), nullable=True),
            sa.Column("embedding", Vector(768), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
        )
        op.create_index("ix_media_assets_owner_id", "media_assets", ["owner_id"])

        if bind.dialect.name == "postgresql":
            op.execute(
                sa.text(
                    "CREATE INDEX IF NOT EXISTS ix_media_assets_embedding_hnsw "
                    "ON media_assets USING hnsw (embedding vector_cosine_ops)"
                )
            )
            op.execute(
                sa.text(
                    "ALTER TABLE media_assets ADD COLUMN IF NOT EXISTS search_tsv tsvector "
                    "GENERATED ALWAYS AS ("
                    "to_tsvector('english', "
                    "coalesce(filename, '') || ' ' || "
                    "coalesce(ai_description, '') || ' ' || "
                    "coalesce(ai_category, '') || ' ' || "
                    "coalesce(ai_tags::text, '') || ' ' || "
                    "coalesce(ai_objects::text, '') || ' ' || "
                    "coalesce(ocr_text, '')"
                    ")) STORED"
                )
            )
            op.execute(
                sa.text(
                    "CREATE INDEX IF NOT EXISTS ix_media_assets_search_tsv "
                    "ON media_assets USING gin (search_tsv)"
                )
            )
            op.execute(sa.text("ALTER TABLE media_assets ENABLE ROW LEVEL SECURITY"))


def downgrade() -> None:
    op.drop_table("media_assets")
