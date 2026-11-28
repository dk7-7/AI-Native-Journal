import asyncio

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.models.user import User, UserRole
from app.db.session import async_session_factory, engine


async def seed_admin_if_missing() -> User:
    settings = get_settings()
    async with async_session_factory() as db:
        res = await db.execute(
            select(User).where(
                (User.email == settings.ADMIN_EMAIL) | (User.role == UserRole.ADMIN)
            )
        )
        admin = res.scalars().first()
        if admin:
            return admin

        admin = User(
            email=settings.ADMIN_EMAIL,
            password_hash=hash_password(settings.ADMIN_PASSWORD),
            full_name=settings.ADMIN_FULL_NAME,
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        await db.commit()
        await db.refresh(admin)
        return admin


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    admin = await seed_admin_if_missing()
    print(f"Admin ensured: {admin.email} ({admin.role.value})")


if __name__ == "__main__":
    asyncio.run(main())
