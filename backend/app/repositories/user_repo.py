from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.role_change import RoleChange
from app.db.models.user import User


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_email(self, email: str) -> Optional[User]:
        res = await self.db.execute(select(User).where(User.email == email))
        return res.scalar_one_or_none()

    async def get_by_id(self, user_id: str) -> Optional[User]:
        res = await self.db.execute(select(User).where(User.id == user_id))
        return res.scalar_one_or_none()

    async def list_all(self) -> List[User]:
        res = await self.db.execute(select(User).order_by(User.created_at.desc()))
        return list(res.scalars().all())

    async def create(self, user: User) -> User:
        self.db.add(user)
        await self.db.flush()
        return user

    async def add_role_change(self, entry: RoleChange) -> RoleChange:
        self.db.add(entry)
        await self.db.flush()
        return entry

    async def list_role_changes(self, limit: int = 100) -> List[RoleChange]:
        res = await self.db.execute(
            select(RoleChange).order_by(RoleChange.created_at.desc()).limit(limit)
        )
        return list(res.scalars().all())
