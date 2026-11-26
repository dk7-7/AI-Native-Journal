from typing import List, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.content import Content, ContentStatus
from app.db.models.user import User, UserRole
from app.repositories.category_repo import CategoryRepository
from app.schemas.activity import (
    DashboardArticleCounts,
    DashboardRecentItem,
    DashboardStatsOut,
)
from app.services.cover_processing import build_cover_srcset


def scope_filter(current_user: User) -> Tuple[List, str]:
    """Return SQLAlchemy WHERE clauses and scope label derived strictly from JWT role."""
    filters = [Content.is_deleted.is_(False)]
    if current_user.role == UserRole.ADMIN:
        return filters, "all"
    filters.append(Content.author_id == current_user.id)
    return filters, "own"


def _to_recent_item(c: Content, author_name: str | None) -> DashboardRecentItem:
    return DashboardRecentItem(
        id=c.id,
        title=c.title,
        status=c.status.value,
        content_version=c.content_version or 1,
        updated_at=c.updated_at,
        author_id=c.author_id,
        author_name=author_name,
        cover_image_url=c.cover_image_url,
        cover_image_blur=c.cover_image_blur,
        cover_image_srcset=build_cover_srcset(c.cover_image_url),
    )


class DashboardService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.categories = CategoryRepository(db)

    async def get_stats(self, current_user: User) -> DashboardStatsOut:
        filters, scope = scope_filter(current_user)

        # Single GROUP BY status query with shared role-aware scope filter
        count_stmt = (
            select(Content.status, func.count(Content.id))
            .where(*filters)
            .group_by(Content.status)
        )
        rows = (await self.db.execute(count_stmt)).all()
        by_status = {
            (st.value if hasattr(st, "value") else str(st)): int(cnt)
            for st, cnt in rows
        }

        counts = DashboardArticleCounts(
            drafts=by_status.get(ContentStatus.DRAFT.value, 0),
            pending_review=by_status.get(ContentStatus.PENDING_REVIEW.value, 0),
            approved=by_status.get(ContentStatus.APPROVED.value, 0),
            published=by_status.get(ContentStatus.PUBLISHED.value, 0),
        )

        # Recent articles using the exact same scope filter
        recent_stmt = (
            select(Content, User.full_name)
            .outerjoin(User, Content.author_id == User.id)
            .where(*filters)
            .order_by(Content.updated_at.desc())
            .limit(6)
        )
        recent_rows = (await self.db.execute(recent_stmt)).all()
        recent = [_to_recent_item(c, author_name) for c, author_name in recent_rows]

        # Editor/Admin review queue (excludes editor's own submissions)
        review_queue_count: int | None = None
        needs_review: List[DashboardRecentItem] = []
        if current_user.role in (UserRole.EDITOR, UserRole.ADMIN):
            review_filters = [
                Content.is_deleted.is_(False),
                Content.status == ContentStatus.PENDING_REVIEW,
            ]
            if current_user.role == UserRole.EDITOR:
                review_filters.append(Content.author_id != current_user.id)

            rq_res = await self.db.execute(
                select(func.count(Content.id)).where(*review_filters)
            )
            review_queue_count = int(rq_res.scalar_one() or 0)

            if current_user.role == UserRole.EDITOR:
                nr_stmt = (
                    select(Content, User.full_name)
                    .outerjoin(User, Content.author_id == User.id)
                    .where(*review_filters)
                    .order_by(Content.updated_at.desc())
                    .limit(6)
                )
                nr_rows = (await self.db.execute(nr_stmt)).all()
                needs_review = [
                    _to_recent_item(c, author_name) for c, author_name in nr_rows
                ]

        cat_count = await self.categories.count()
        total_content = sum(by_status.values())

        return DashboardStatsOut(
            scope=scope,  # type: ignore[arg-type]
            stats=counts,
            recent=recent,
            review_queue_count=review_queue_count,
            needs_review=needs_review,
            content_by_status=by_status,
            pending_approvals=review_queue_count or 0,
            total_categories=cat_count,
            total_content=total_content,
        )
