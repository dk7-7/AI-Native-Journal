from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.category import Category


async def get_others_category(db: AsyncSession) -> Category:
    category = (
        await db.execute(select(Category).where(Category.slug == "others"))
    ).scalar_one_or_none()
    if category:
        return category
    category = Category(
        name="Others",
        slug="others",
        description="Articles that don't fit another category",
    )
    db.add(category)
    await db.flush()
    return category


async def resolve_category_id(
    db: AsyncSession,
    value: str | None,
    confidence: float | None = None,
) -> str:
    if confidence is not None and confidence < 0.6:
        return (await get_others_category(db)).id
    if value:
        category = (
            await db.execute(
                select(Category).where(
                    (Category.id == value)
                    | (func.lower(Category.name) == value.strip().lower())
                    | (func.lower(Category.slug) == value.strip().lower())
                )
            )
        ).scalar_one_or_none()
        if category:
            return category.id
    return (await get_others_category(db)).id
