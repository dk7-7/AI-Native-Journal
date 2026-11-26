from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.activity_log import ActivityLog


class ActivityRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, entry: ActivityLog) -> ActivityLog:
        self.db.add(entry)
        await self.db.flush()
        return entry

    async def list_recent(
        self,
        limit: int = 50,
        actor_type: Optional[str] = None,
        entity_type: Optional[str] = None,
    ) -> List[ActivityLog]:
        stmt = select(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(limit)
        if actor_type:
            stmt = stmt.where(ActivityLog.actor_type == actor_type)
        if entity_type:
            stmt = stmt.where(ActivityLog.entity_type == entity_type)
        res = await self.db.execute(stmt)
        return list(res.scalars().all())
