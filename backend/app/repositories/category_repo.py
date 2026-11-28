from typing import List, Optional

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.category import Category


class CategoryRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_all(self) -> List[Category]:
        res = await self.db.execute(
            select(Category).order_by(
                case((Category.slug == "others", 1), else_=0),
                Category.name.asc(),
            )
        )
        return list(res.scalars().all())

    async def get_by_id(self, category_id: str) -> Optional[Category]:
        res = await self.db.execute(select(Category).where(Category.id == category_id))
        return res.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Optional[Category]:
        res = await self.db.execute(select(Category).where(Category.slug == slug))
        return res.scalar_one_or_none()

    async def count(self) -> int:
        res = await self.db.execute(select(func.count()).select_from(Category))
        return int(res.scalar_one())

    async def create(self, category: Category) -> Category:
        self.db.add(category)
        await self.db.flush()
        return category

    async def delete(self, category: Category) -> None:
        await self.db.delete(category)
        await self.db.flush()
