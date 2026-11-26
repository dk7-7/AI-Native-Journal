from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.activity_log import ActivityLog
from app.repositories.activity_repo import ActivityRepository


class ActivityService:
    def __init__(self, db: AsyncSession):
        self.repo = ActivityRepository(db)

    async def log(
        self,
        actor_type: str,
        actor_id: str,
        action: str,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        actor_role: Optional[str] = None,
    ) -> ActivityLog:
        entry = ActivityLog(
            actor_type=actor_type,
            actor_id=actor_id,
            actor_role=actor_role,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=details,
        )
        return await self.repo.create(entry)

    async def list_recent(
        self,
        limit: int = 50,
        actor_type: Optional[str] = None,
        entity_type: Optional[str] = None,
    ) -> List[ActivityLog]:
        return await self.repo.list_recent(limit=limit, actor_type=actor_type, entity_type=entity_type)
