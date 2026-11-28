"""add pgvector HNSW, tsvector GIN, and chunk metadata columns

Revision ID: 0005_pgvector_fts_and_chunk_metadata
Revises: 0004_add_qa_history_timings
Create Date: 2026-11-27
"""

from alembic import op
import sqlalchemy as sa


revision = "0005_pgvector_fts_chunks"
down_revision = "0004_add_qa_history_timings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    doc_cols = {c["name"] for c in insp.get_columns("documents")}
    chunk_cols = {c["name"] for c in insp.get_columns("document_chunks")}
    if "embedding_dim" not in doc_cols:
        op.add_column("documents", sa.Column("embedding_dim", sa.Integer(), nullable=False, server_default="768"))
    if "section_id" not in chunk_cols:
        op.add_column("document_chunks", sa.Column("section_id", sa.String(length=120), nullable=True))
    if "heading" not in chunk_cols:
        op.add_column("document_chunks", sa.Column("heading", sa.String(length=255), nullable=True))
    if "embedding_text" not in chunk_cols:
        op.add_column("document_chunks", sa.Column("embedding_text", sa.Text(), nullable=True))
    if "embedding_dim" not in chunk_cols:
        op.add_column("document_chunks", sa.Column("embedding_dim", sa.Integer(), nullable=False, server_default="768"))
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.execute(
            """
            ALTER TABLE document_chunks
            ALTER COLUMN embedding TYPE vector(768)
            USING CASE
                WHEN embedding IS NULL THEN NULL
                ELSE embedding::text::vector(768)
            END
            """
        )
        op.execute(
            """
            CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_hnsw
            ON document_chunks USING hnsw (embedding vector_cosine_ops)
            """
        )
        op.execute(
            """
            ALTER TABLE document_chunks
            ADD COLUMN IF NOT EXISTS search_tsv tsvector
            GENERATED ALWAYS AS (
                to_tsvector('english', coalesce(heading, '') || ' ' || text)
            ) STORED
            """
        )
        op.execute(
            """
            CREATE INDEX IF NOT EXISTS ix_document_chunks_search_tsv
            ON document_chunks USING gin (search_tsv)
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_document_chunks_search_tsv")
        op.execute("ALTER TABLE document_chunks DROP COLUMN IF EXISTS search_tsv")
        op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding_hnsw")
        op.execute(
            "ALTER TABLE document_chunks ALTER COLUMN embedding TYPE json USING embedding::text::json"
        )
    op.drop_column("document_chunks", "embedding_dim")
    op.drop_column("document_chunks", "embedding_text")
    op.drop_column("document_chunks", "heading")
    op.drop_column("document_chunks", "section_id")
    op.drop_column("documents", "embedding_dim")
