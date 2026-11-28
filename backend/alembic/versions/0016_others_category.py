"""Add the built-in Others category and assign uncategorized articles.

Revision ID: 0016_others_category
Revises: 0015_agent_pending_action_admin_ops
"""

import uuid

import sqlalchemy as sa
from alembic import op

revision = "0016_others_category"
down_revision = "0015_admin_ops_actions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    categories = sa.table(
        "categories",
        sa.column("id", sa.String(length=36)),
        sa.column("name", sa.String(length=120)),
        sa.column("slug", sa.String(length=140)),
        sa.column("description", sa.Text()),
    )
    row = bind.execute(
        sa.select(categories.c.id).where(categories.c.slug == "others")
    ).first()
    if row is None:
        bind.execute(
            sa.insert(categories).values(
                id=str(uuid.uuid4()),
                name="Others",
                slug="others",
                description="Articles that don't fit another category",
            )
        )
        row = bind.execute(
            sa.select(categories.c.id).where(categories.c.slug == "others")
        ).first()

    if row is not None:
        content = sa.table(
            "content",
            sa.column("category_id", sa.String(length=36)),
        )
        bind.execute(
            sa.update(content)
            .where(content.c.category_id.is_(None))
            .values(category_id=row[0])
        )


def downgrade() -> None:
    # Others is a built-in fallback category; removing it would orphan assigned articles.
    pass
