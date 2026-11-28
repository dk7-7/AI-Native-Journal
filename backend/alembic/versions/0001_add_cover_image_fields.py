"""Add cover image width, height, blur, and credit columns to content.

Revision ID: 0001_cover_image_fields
Revises:
Create Date: 2026-11-26
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_cover_image_fields"
down_revision = "0000_baseline_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    existing = {c["name"] for c in sa.inspect(bind).get_columns("content")}
    if "cover_image_width" not in existing:
        op.add_column("content", sa.Column("cover_image_width", sa.Integer(), nullable=True))
    if "cover_image_height" not in existing:
        op.add_column("content", sa.Column("cover_image_height", sa.Integer(), nullable=True))
    if "cover_image_blur" not in existing:
        op.add_column("content", sa.Column("cover_image_blur", sa.Text(), nullable=True))
    if "cover_image_credit" not in existing:
        op.add_column("content", sa.Column("cover_image_credit", sa.String(length=120), nullable=True))


def downgrade() -> None:
    op.drop_column("content", "cover_image_credit")
    op.drop_column("content", "cover_image_blur")
    op.drop_column("content", "cover_image_height")
    op.drop_column("content", "cover_image_width")
