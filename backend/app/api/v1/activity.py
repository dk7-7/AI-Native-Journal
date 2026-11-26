from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.activity import ActivityLogOut
from app.services.activity_service import ActivityService

router = APIRouter(prefix="/activity", tags=["activity"])


@router.get("", response_model=List[ActivityLogOut])
async def list_activity(
    actor_type: Optional[str] = None,
    entity_type: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logs = await ActivityService(db).list_recent(
        limit=limit, actor_type=actor_type, entity_type=entity_type
    )
    if current_user.role.value == "user":
        return [l for l in logs if l.actor_id == current_user.id]
    if current_user.role.value == "editor":
        return [
            l
            for l in logs
            if l.action.startswith(("approval.", "content.submit", "category."))
            or l.actor_id == current_user.id
        ]
    return logs
