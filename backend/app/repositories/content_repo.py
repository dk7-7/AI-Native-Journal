from typing import Dict, List, Optional, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.content import Content, ContentStatus, ContentTag, ContentVersion


class ContentRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, content_id: str) -> Optional[Content]:
        res = await self.db.execute(
            select(Content).where(Content.id == content_id, Content.is_deleted.is_(False))
        )
        return res.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Optional[Content]:
        res = await self.db.execute(select(Content).where(Content.slug == slug))
        return res.scalar_one_or_none()

    async def list_paginated(
        self,
        status: Optional[ContentStatus] = None,
        allowed_statuses: Optional[List[ContentStatus]] = None,
        author_id: Optional[str] = None,
        category_id: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        size: int = 15,
    ) -> Tuple[List[Content], int]:
        filters = [Content.is_deleted.is_(False)]
        if status:
            filters.append(Content.status == status)
        elif allowed_statuses is not None:
            filters.append(Content.status.in_(allowed_statuses))
        if author_id:
            filters.append(Content.author_id == author_id)
        if category_id:
            filters.append(Content.category_id == category_id)
        if search:
            pattern = f"%{search}%"
            filters.append(
                or_(
                    Content.title.ilike(pattern),
                    Content.summary.ilike(pattern),
                    Content.body_html.ilike(pattern),
                )
            )

        count_stmt = select(func.count()).select_from(Content).where(*filters)
        total = int((await self.db.execute(count_stmt)).scalar_one())

        stmt = (
            select(Content)
            .where(*filters)
            .order_by(Content.updated_at.desc())
            .offset((page - 1) * size)
            .limit(size)
        )
        items = list((await self.db.execute(stmt)).scalars().all())
        return items, total

    async def count_by_status(self) -> Dict[str, int]:
        stmt = (
            select(Content.status, func.count())
            .where(Content.is_deleted.is_(False))
            .group_by(Content.status)
        )
        rows = (await self.db.execute(stmt)).all()
        return {status.value if hasattr(status, "value") else str(status): int(cnt) for status, cnt in rows}

    async def create(self, content: Content, tags: List[str]) -> Content:
        self.db.add(content)
        await self.db.flush()
        for t in tags:
            self.db.add(ContentTag(content_id=content.id, tag=t))
        self.db.add(
            ContentVersion(
                content_id=content.id,
                body_html=content.body_html,
                edited_by=content.author_id,
            )
        )
        await self.db.flush()
        await self.db.refresh(content)
        return content

    async def replace_tags(self, content: Content, tags: List[str]) -> None:
        content.tags.clear()
        await self.db.flush()
        for t in tags:
            content.tags.append(ContentTag(content_id=content.id, tag=t))

    async def add_version(self, content_id: str, body_html: str, edited_by: Optional[str]) -> None:
        self.db.add(
            ContentVersion(
                content_id=content_id,
                body_html=body_html,
                edited_by=edited_by,
            )
        )
        await self.db.flush()
