import asyncio
import json
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.coordinator import AGENT_REGISTRY
from app.core.deps import get_current_user, require_roles
from app.core.errors import NotFoundError
from app.db.models.agent_run import AgentConversation, AgentRun
from app.db.models.user import User, UserRole
from app.db.session import get_db
from app.schemas.agents import (
    AIActivityStatusResponse,
    AgentConversationCreate,
    AgentConversationResponse,
    AgentDescriptor,
    AgentPendingActionResponse,
    AgentRunCreate,
    AgentRunListResponse,
    AgentRunResponse,
    AgentRunRetryRequest,
)
from app.services.agent_service import AgentWorkflowService, run_agent_workflow_task

router = APIRouter(prefix="/agents", tags=["agents"])
limiter = Limiter(key_func=get_remote_address)


def scoped_run_query(current_user: User = Depends(get_current_user)):
    """Always scope AgentRun queries to the signed-in user (no admin bypass)."""
    return select(AgentRun).where(AgentRun.user_id == current_user.id)


@router.get("", response_model=List[AgentDescriptor])
async def list_agents(current_user: User = Depends(get_current_user)):
    if current_user.role == UserRole.ADMIN:
        return [
            AgentDescriptor(
                name="admin_assistant_agent",
                display_name="Admin Assistant",
                description="Handles user administration and pending approval operations with confirmation.",
                capabilities=["Inspect users and roles", "Manage pending approvals", "Confirmation-gated admin actions"],
                allowed_tools=["list_users", "get_user", "change_user_role", "list_pending_approvals", "approve_article", "reject_article"],
                allowed_roles=[UserRole.ADMIN.value],
                status="active",
            )
        ]
    return [
        AgentDescriptor(
            name=a.name,
            display_name=a.display_name,
            description=a.description,
            capabilities=a.capabilities,
            allowed_tools=a.allowed_tools,
            allowed_roles=a.allowed_roles,
            status=a.status,
        )
        for a in AGENT_REGISTRY
        if current_user.role.value in a.allowed_roles
    ]


@router.get("/activity-status", response_model=AIActivityStatusResponse)
@limiter.limit("60/minute")
async def get_ai_activity_status(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await AgentWorkflowService(db).get_ai_activity_status(current_user)


@router.get("/monitoring")
@limiter.limit("60/minute")
async def get_admin_monitoring(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    """Admin-only monitoring metrics: error rates by agent, failed runs, p50/p95 latency."""
    from sqlalchemy import select
    from app.db.models.agent_run import AgentRun
    from app.db.models.document import QAHistory

    runs = list((await db.execute(select(AgentRun).order_by(AgentRun.created_at.desc()).limit(200))).scalars().all())
    qa_rows = list((await db.execute(select(QAHistory).order_by(QAHistory.created_at.desc()).limit(200))).scalars().all())

    by_agent: dict = {}
    latencies: list = []
    failed_runs: list = []
    blocked_count = 0
    for r in runs:
        if r.status == "blocked":
            blocked_count += 1
            continue
        st = by_agent.setdefault(r.agent_name, {"total": 0, "failed": 0})
        st["total"] += 1
        if r.status == "failed":
            st["failed"] += 1
            failed_runs.append(
                {
                    "id": r.id,
                    "agent_name": r.agent_name,
                    "task": r.task[:120],
                    "error": r.error,
                    "trace_id": r.trace_id,
                    "created_at": r.created_at.isoformat(),
                }
            )
        if r.duration_ms is not None:
            latencies.append(r.duration_ms)

    for q in qa_rows:
        t = (q.timings or {}).get("total")
        if isinstance(t, (int, float)):
            latencies.append(int(t))

    lat_sorted = sorted(latencies)
    p50 = lat_sorted[int(0.50 * (len(lat_sorted) - 1))] if lat_sorted else 0
    p95 = lat_sorted[int(0.95 * (len(lat_sorted) - 1))] if lat_sorted else 0

    error_rates = {
        ag: round((v["failed"] / v["total"]) * 100.0, 1) if v["total"] else 0.0
        for ag, v in by_agent.items()
    }
    return {
        "total_agent_runs": len(runs),
        "total_qa_queries": len(qa_rows),
        "blocked_runs_count": blocked_count,
        "error_rates_by_agent": error_rates,
        "failed_runs": failed_runs[:10],
        "latency_p50_ms": p50,
        "latency_p95_ms": p95,
    }


@router.get("/budget")
@limiter.limit("60/minute")
async def get_my_ai_budget(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.ai.llm_gateway import get_daily_token_limit, get_user_daily_usage

    used = await get_user_daily_usage(db, current_user.id)
    limit = get_daily_token_limit(current_user.role)
    return {
        "used_tokens": used,
        "daily_limit": limit,
        "remaining_tokens": max(0, limit - used),
    }


@router.get("/usage")
@limiter.limit("60/minute")
async def get_admin_ai_usage(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    """Admin-only AI token & cost breakdown by feature, model, day, and top users."""
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import select
    from app.core.config import get_settings
    from app.db.models.llm_usage import LLMUsage

    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    rows = list(
        (
            await db.execute(
                select(LLMUsage)
                .where(LLMUsage.created_at >= cutoff)
                .order_by(LLMUsage.created_at.desc())
                .limit(2000)
            )
        ).scalars().all()
    )

    by_feature: dict = {}
    by_model: dict = {}
    by_day: dict = {}
    by_user: dict = {}
    retry_count = 0
    fallback_count = 0
    total_tokens = 0
    total_cached = 0
    total_cost = 0.0

    for r in rows:
        tot = r.input_tokens + r.output_tokens + r.thinking_tokens
        total_tokens += tot
        total_cached += r.cached_tokens
        total_cost += r.estimated_cost_usd
        if r.status == "retry":
            retry_count += 1
        elif r.status == "fallback":
            fallback_count += 1

        f_st = by_feature.setdefault(r.feature, {"calls": 0, "tokens": 0, "cost_usd": 0.0})
        f_st["calls"] += 1
        f_st["tokens"] += tot
        f_st["cost_usd"] = round(f_st["cost_usd"] + r.estimated_cost_usd, 6)

        m_st = by_model.setdefault(r.model, {"calls": 0, "tokens": 0, "cost_usd": 0.0})
        m_st["calls"] += 1
        m_st["tokens"] += tot
        m_st["cost_usd"] = round(m_st["cost_usd"] + r.estimated_cost_usd, 6)

        day_k = r.created_at.strftime("%Y-%m-%d")
        d_st = by_day.setdefault(day_k, {"calls": 0, "tokens": 0, "cost_usd": 0.0})
        d_st["calls"] += 1
        d_st["tokens"] += tot
        d_st["cost_usd"] = round(d_st["cost_usd"] + r.estimated_cost_usd, 6)

        if r.user_id:
            u_st = by_user.setdefault(r.user_id, {"user_id": r.user_id, "tokens": 0, "cost_usd": 0.0})
            u_st["tokens"] += tot
            u_st["cost_usd"] = round(u_st["cost_usd"] + r.estimated_cost_usd, 6)

    top_users = sorted(by_user.values(), key=lambda x: x["tokens"], reverse=True)[:10]
    most_expensive = [
        {
            "id": r.id,
            "feature": r.feature,
            "model": r.model,
            "tokens": r.input_tokens + r.output_tokens + r.thinking_tokens,
            "cost_usd": r.estimated_cost_usd,
            "created_at": r.created_at.isoformat(),
        }
        for r in sorted(rows, key=lambda x: x.estimated_cost_usd, reverse=True)[:5]
    ]
    return {
        "total_calls": len(rows),
        "total_tokens": total_tokens,
        "total_cached_tokens": total_cached,
        "total_cost_usd": round(total_cost, 6),
        "monthly_budget_usd": get_settings().AI_MONTHLY_BUDGET_USD,
        "retry_count": retry_count,
        "fallback_count": fallback_count,
        "by_feature": by_feature,
        "by_model": by_model,
        "by_day": by_day,
        "top_users": top_users,
        "most_expensive_requests": most_expensive,
    }


@router.get("/conversations", response_model=List[AgentConversationResponse])
@limiter.limit("60/minute")
async def list_my_conversations(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        await db.execute(
            select(AgentConversation)
            .where(AgentConversation.user_id == current_user.id)
            .order_by(AgentConversation.created_at.desc())
            .limit(50)
        )
    ).scalars().all()
    return [
        AgentConversationResponse(
            id=c.id, user_id=c.user_id, title=c.title, created_at=c.created_at
        )
        for c in rows
    ]


@router.post("/conversations", response_model=AgentConversationResponse, status_code=201)
@limiter.limit("30/minute")
async def create_my_conversation(
    request: Request,
    payload: AgentConversationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    import uuid
    import nh3

    conv = AgentConversation(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        title=nh3.clean(payload.title or "New Agent Thread", tags=set()).strip()[:200]
        or "New Agent Thread",
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return AgentConversationResponse(
        id=conv.id, user_id=conv.user_id, title=conv.title, created_at=conv.created_at
    )


@router.post("/runs", response_model=AgentRunResponse, status_code=201)
@limiter.limit("20/minute")
async def submit_agent_run(
    request: Request,
    payload: AgentRunCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AgentWorkflowService(db)
    if current_user.role == UserRole.ADMIN:
        run = await svc.create_run(current_user, payload.task)
        detail = "Admins use the Admin Assistant."
        now = datetime.now(timezone.utc)
        run.status = "redirected"
        run.finished_at = now
        run.steps = [
            {
                "step": "redirected",
                "detail": detail,
                "status": "redirected",
                "timestamp": now.isoformat(),
            }
        ]
        run.result = {"summary": detail, "blocks": [{"type": "text", "text": detail}]}
        await db.commit()
        raise HTTPException(status_code=403, detail=detail)
    combined_media = list(dict.fromkeys([*(payload.media_ids or []), *(payload.attachments or [])]))
    run = await svc.create_run(
        current_user,
        payload.task,
        agent_name=payload.agent_name,
        media_ids=combined_media,
        conversation_id=payload.conversation_id,
    )
    background_tasks.add_task(run_agent_workflow_task, run.id)
    return svc.to_response(run)


@router.get("/runs", response_model=AgentRunListResponse)
@limiter.limit("60/minute")
async def list_agent_runs(
    request: Request,
    status: Optional[str] = Query(default=None),
    agent_name: Optional[str] = Query(default=None),
    conversation_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    scoped_stmt=Depends(scoped_run_query),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AgentWorkflowService(db)
    stmt = scoped_stmt.order_by(AgentRun.created_at.desc())
    if status:
        stmt = stmt.where(AgentRun.status == status)
    if agent_name:
        stmt = stmt.where(AgentRun.agent_name == agent_name)
    if conversation_id:
        stmt = stmt.where(AgentRun.conversation_id == conversation_id)
    runs = list((await db.execute(stmt.limit(limit))).scalars().all())
    items = []
    for r in runs:
        pa = await svc.get_pending_action_for_run(r.id)
        items.append(svc.to_response(r, pending_action=pa))
    return AgentRunListResponse(
        items=items,
        total=len(items),
    )


@router.get("/runs/latest", response_model=Optional[AgentRunResponse])
@limiter.limit("60/minute")
async def get_latest_agent_run(
    request: Request,
    scoped_stmt=Depends(scoped_run_query),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AgentWorkflowService(db)
    run = (
        await db.execute(scoped_stmt.order_by(AgentRun.created_at.desc()).limit(1))
    ).scalar_one_or_none()
    if not run:
        return None
    pa = await svc.get_pending_action_for_run(run.id)
    return svc.to_response(run, pending_action=pa)


@router.get("/runs/{run_id}", response_model=AgentRunResponse)
@limiter.limit("60/minute")
async def get_agent_run(
    request: Request,
    run_id: str,
    scoped_stmt=Depends(scoped_run_query),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AgentWorkflowService(db)
    run = (
        await db.execute(scoped_stmt.where(AgentRun.id == run_id))
    ).scalar_one_or_none()
    if not run:
        raise NotFoundError("AgentRun", run_id)
    pa = await svc.get_pending_action_for_run(run.id)
    return svc.to_response(run, pending_action=pa)


@router.post("/actions/{action_id}/confirm", response_model=AgentPendingActionResponse)
@limiter.limit("20/minute")
async def confirm_agent_action(
    request: Request,
    action_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AgentWorkflowService(db)
    act = await svc.confirm_action(action_id, current_user)
    return svc.action_to_response(act)


@router.post("/actions/{action_id}/cancel", response_model=AgentPendingActionResponse)
@limiter.limit("30/minute")
async def cancel_agent_action(
    request: Request,
    action_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AgentWorkflowService(db)
    act = await svc.cancel_action(action_id, current_user)
    return svc.action_to_response(act)


@router.post("/runs/{run_id}/cancel", response_model=AgentRunResponse)
@limiter.limit("30/minute")
async def cancel_agent_run(
    request: Request,
    run_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AgentWorkflowService(db)
    run = await svc.cancel_run(run_id, current_user)
    return svc.to_response(run)


@router.post("/runs/{run_id}/retry", response_model=AgentRunResponse)
@limiter.limit("20/minute")
async def retry_agent_run(
    request: Request,
    run_id: str,
    background_tasks: BackgroundTasks,
    payload: Optional[AgentRunRetryRequest] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AgentWorkflowService(db)
    run = await svc.retry_run(
        run_id,
        current_user,
        media_ids=payload.media_ids if payload else None,
    )
    background_tasks.add_task(run_agent_workflow_task, run.id)
    pa = await svc.get_pending_action_for_run(run.id)
    return svc.to_response(run, pending_action=pa)


@router.get("/runs/{run_id}/stream")
async def stream_agent_run(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = AgentWorkflowService(db)
    await svc.get_run(run_id, current_user)

    async def _gen():
        last_key = ""
        for _ in range(90):
            run = await svc.get_run(run_id, current_user)
            await db.refresh(run)
            pa = await svc.get_pending_action_for_run(run.id)
            payload = svc.to_response(run, pending_action=pa).model_dump(mode="json")
            key = f"{run.status}:{len(run.steps or [])}:{pa.status if pa else ''}"
            if key != last_key:
                last_key = key
                yield f"data: {json.dumps(payload)}\n\n"
            if run.status in ("succeeded", "failed", "cancelled", "awaiting_confirmation"):
                break
            await asyncio.sleep(1.0)

    return StreamingResponse(_gen(), media_type="text/event-stream")
