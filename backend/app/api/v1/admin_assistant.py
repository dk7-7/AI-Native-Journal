"""Dedicated Admin Assistant router (/api/v1/admin/assistant/*).

Every endpoint re-reads the requesting user's role from the database
and returns 404 to non-admins.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.admin_assistant import AdminAssistantService, verify_admin_from_db
from app.core.deps import get_current_user
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.agents import (
    AgentPendingActionResponse,
    AgentRunListResponse,
    AgentRunResponse,
)
from app.services.agent_service import AgentWorkflowService

router = APIRouter(prefix="/admin/assistant", tags=["admin-assistant"])


class AdminAssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = None


@router.post("/chat", response_model=AgentRunResponse)
async def admin_assistant_chat(
    payload: AdminAssistantChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    admin = await verify_admin_from_db(db, current_user)
    return await AdminAssistantService(db).chat(
        admin, payload.message, conversation_id=payload.conversation_id
    )


@router.get("/history", response_model=AgentRunListResponse)
async def admin_assistant_history(
    limit: int = Query(default=50, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    admin = await verify_admin_from_db(db, current_user)
    items = await AdminAssistantService(db).history(admin, limit=limit)
    return AgentRunListResponse(items=items, total=len(items))


@router.post("/actions/{action_id}/confirm", response_model=AgentPendingActionResponse)
async def admin_assistant_confirm_action(
    action_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    admin = await verify_admin_from_db(db, current_user)
    svc = AgentWorkflowService(db)
    act = await svc.confirm_action(action_id, admin)
    return svc.action_to_response(act)


@router.post("/actions/{action_id}/cancel", response_model=AgentPendingActionResponse)
async def admin_assistant_cancel_action(
    action_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    admin = await verify_admin_from_db(db, current_user)
    svc = AgentWorkflowService(db)
    act = await svc.cancel_action(action_id, admin)
    return svc.action_to_response(act)
