import asyncio
import json
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.notification import (
    NotificationListResponse,
    NotificationOut,
    NotificationPreferencesResponse,
    NotificationPreferencesUpdate,
    UnreadCountResponse,
)
from app.services.notification_service import NotificationService, notification_broker

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListResponse)
@limiter.limit("60/minute")
async def list_notifications(
    request: Request,
    cursor: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=50),
    unread_only: bool = Query(default=False),
    type: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await NotificationService(db).list_notifications(
        current_user.id,
        cursor=cursor,
        limit=limit,
        unread_only=unread_only,
        notif_type=type,
    )


@router.get("/unread-count", response_model=UnreadCountResponse)
@limiter.limit("120/minute")
async def get_unread_count(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    count = await NotificationService(db).unread_count(current_user.id)
    return UnreadCountResponse(unread_count=count)


@router.post("/{notification_id}/read", response_model=NotificationOut)
@limiter.limit("60/minute")
async def mark_notification_read(
    request: Request,
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await NotificationService(db).mark_read(current_user.id, notification_id)


@router.post("/{notification_id}/unread", response_model=NotificationOut)
@limiter.limit("60/minute")
async def mark_notification_unread(
    request: Request,
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await NotificationService(db).mark_unread(current_user.id, notification_id)


@router.post("/read-all")
@limiter.limit("30/minute")
async def mark_all_notifications_read(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    updated = await NotificationService(db).mark_all_read(current_user.id)
    return {"updated": updated}


@router.delete("/{notification_id}")
@limiter.limit("60/minute")
async def delete_notification(
    request: Request,
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await NotificationService(db).delete_notification(current_user.id, notification_id)
    return {"deleted": True}


@router.delete("")
@limiter.limit("30/minute")
async def clear_read_notifications(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    deleted = await NotificationService(db).clear_read(current_user.id)
    return {"deleted": deleted}


@router.get("/preferences", response_model=NotificationPreferencesResponse)
async def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await NotificationService(db).get_preferences(
        current_user.id, current_user.role.value
    )


@router.put("/preferences", response_model=NotificationPreferencesResponse)
@limiter.limit("30/minute")
async def update_notification_preferences(
    request: Request,
    payload: NotificationPreferencesUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await NotificationService(db).update_preferences(
        current_user.id, current_user.role.value, payload
    )


@router.get("/stream")
async def stream_notifications(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    initial_unread = await NotificationService(db).unread_count(current_user.id)
    queue = notification_broker.subscribe(current_user.id)

    async def event_generator():
        try:
            yield f"event: unread_count\ndata: {json.dumps({'unread_count': initial_unread})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=25.0)
                    yield f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n"
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            notification_broker.unsubscribe(current_user.id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
