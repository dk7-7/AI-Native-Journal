"""add unique constraint (document_id, chunk_index) on document_chunks

Revision ID: 0008_chunk_unique_constraint
Revises: 0007_indexing_progress
Create Date: 2026-11-27
"""

from alembic import op
import sqlalchemy as sa


revision = "0008_chunk_unique_constraint"
down_revision = "0007_indexing_progress"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing_constraints = {
        c["name"] for c in sa.inspect(bind).get_unique_constraints("document_chunks")
    }
    if "uq_document_chunks_doc_idx" not in existing_constraints:
        # Remove any pre-existing duplicates before adding the unique constraint
        op.execute(
            sa.text(
                "DELETE FROM document_chunks a USING document_chunks b "
                "WHERE a.ctid < b.ctid AND a.document_id = b.document_id AND a.chunk_index = b.chunk_index"
            )
        )
        op.create_unique_constraint(
            "uq_document_chunks_doc_idx",
            "document_chunks",
            ["document_id", "chunk_index"],
        )


def downgrade() -> None:
    op.drop_constraint("uq_document_chunks_doc_idx", "document_chunks", type_="unique")
