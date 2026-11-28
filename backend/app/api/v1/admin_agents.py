"""Admin-only read-only oversight router for AI Agents (/api/v1/admin/agents/*)."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.core.errors import NotFoundError
from app.db.models.activity_log import ActivityLog
from app.db.models.agent_run import AgentPendingAction, AgentRun
from app.db.models.user import User, UserRole
from app.db.session import get_db
from app.schemas.agents import (
    AdminAgentRunDetail,
    AdminAgentRunItem,
    AdminAgentRunListResponse,
)

router = APIRouter(prefix="/admin/agents", tags=["admin-agents"])
limiter = Limiter(key_func=get_remote_address)


async def require_admin_or_404(
    current_user: User = Depends(get_current_user),
) -> User:
    """Return 404 (not 403) when a non-admin accesses /admin/agents/*."""
    if current_user.role != UserRole.ADMIN:
        raise NotFoundError("Endpoint", "admin/agents")
    return current_user


@router.get("/runs", response_model=AdminAgentRunListResponse)
@limiter.limit("60/minute")
async def admin_list_all_agent_runs(
    request: Request,
    user_id: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    agent: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(require_admin_or_404),
):
    """Read-only paginated oversight list of all users' agent runs (no attachments/private chat)."""
    base = select(AgentRun, User.full_name, User.email).join(
        User, User.id == AgentRun.user_id
    )
    count_stmt = select(func.count(AgentRun.id))
    if user_id:
        base = base.where(AgentRun.user_id == user_id)
        count_stmt = count_stmt.where(AgentRun.user_id == user_id)
    if status:
        base = base.where(AgentRun.status == status)
        count_stmt = count_stmt.where(AgentRun.status == status)
    if agent:
        base = base.where(AgentRun.agent_name == agent)
        count_stmt = count_stmt.where(AgentRun.agent_name == agent)

    total = (await db.execute(count_stmt)).scalar_one()
    rows = (
        await db.execute(
            base.order_by(AgentRun.created_at.desc())
            .offset((page - 1) * size)
            .limit(size)
        )
    ).all()

    items = [
        AdminAgentRunItem(
            id=run.id,
            user_id=run.user_id,
            user_name=full_name or "User",
            user_email=email,
            agent_name=run.agent_name,
            task=run.task[:300],
            status=run.status,
            duration_ms=run.duration_ms,
            created_at=run.created_at,
        )
        for run, full_name, email in rows
    ]
    return AdminAgentRunListResponse(items=items, total=total, page=page, size=size)


@router.get("/runs/{run_id}", response_model=AdminAgentRunDetail)
@limiter.limit("60/minute")
async def admin_get_agent_run_detail(
    request: Request,
    run_id: str,
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(require_admin_or_404),
):
    """Read-only oversight detail of any run (logs agent_run_viewed; hides attachments)."""
    row = (
        await db.execute(
            select(AgentRun, User.full_name, User.email)
            .join(User, User.id == AgentRun.user_id)
            .where(AgentRun.id == run_id)
        )
    ).first()
    if not row:
        raise NotFoundError("AgentRun", run_id)
    run, full_name, email = row

    # Audit log every admin view of another user's run (or any oversight view)
    db.add(
        ActivityLog(
            actor_type="user",
            actor_id=admin_user.id,
            actor_role=admin_user.role.value,
            action="agent_run_viewed",
            entity_type="agent_run",
            entity_id=run.id,
            details_json={"target_user_id": run.user_id},
        )
    )
    await db.commit()

    raw_summary = str((run.result or {}).get("summary") or "")
    truncated_summary = (
        (raw_summary[:300] + "...") if len(raw_summary) > 300 else raw_summary
    ) or None

    return AdminAgentRunDetail(
        id=run.id,
        user_id=run.user_id,
        user_name=full_name or "User",
        user_email=email,
        agent_name=run.agent_name,
        task=run.task,
        status=run.status,
        plan=list(run.plan) if run.plan is not None else None,
        steps=list(run.steps or []),
        error=run.error,
        result_summary=truncated_summary,
        duration_ms=run.duration_ms,
        created_at=run.created_at,
    )


@router.get("/actions")
@limiter.limit("60/minute")
async def admin_list_pending_actions(
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(require_admin_or_404),
):
    """Read-only list of pending actions across all users (no confirm/cancel)."""
    rows = (
        await db.execute(
            select(AgentPendingAction, User.full_name)
            .join(User, User.id == AgentPendingAction.user_id)
            .order_by(AgentPendingAction.created_at.desc())
            .limit(100)
        )
    ).all()
    return {
        "items": [
            {
                "id": act.id,
                "run_id": act.run_id,
                "user_id": act.user_id,
                "user_name": full_name or "User",
                "action": act.action,
                "content_id": act.content_id,
                "content_title": act.content_title,
                "status": act.status,
                "created_at": act.created_at.isoformat(),
                "expires_at": act.expires_at.isoformat(),
            }
            for act, full_name in rows
        ]
    }


@router.get("/monitoring")
@limiter.limit("60/minute")
async def admin_oversight_monitoring(
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(require_admin_or_404),
):
    from app.api.v1.agents import get_admin_monitoring

    return await get_admin_monitoring(request=request, db=db, current_user=admin_user)


@router.get("/usage")
@limiter.limit("60/minute")
async def admin_oversight_usage(
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(require_admin_or_404),
):
    from app.api.v1.agents import get_admin_ai_usage

    return await get_admin_ai_usage(request=request, db=db, current_user=admin_user)
