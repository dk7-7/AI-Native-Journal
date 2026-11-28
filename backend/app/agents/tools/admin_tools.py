"""Admin-only agent tools with DB-verified role guard, auditing, and confirmation gates.

Never exposes password hashes, tokens, passkey data, or API keys.
Never includes delete, password reset, or create-admin tools.
"""

import functools
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

import nh3
from sqlalchemy import func, or_, select

from app.agents.tools.cms_tools import ToolContext, _sanitize_for_log
from app.core.errors import NotFoundError, PermissionDenied, ValidationError
from app.db.models.activity_log import ActivityLog
from app.db.models.agent_run import AgentPendingAction
from app.db.models.approval import Approval, ApprovalStatus
from app.db.models.content import Content, ContentStatus
from app.db.models.role_change import RoleChange
from app.db.models.user import User, UserRole

MAX_BULK_TARGETS = 5


def require_admin_from_db(tool_name: str):
    """Decorator that re-reads requesting user's role from DB and audits every call."""

    def decorator(fn: Callable[..., Any]):
        @functools.wraps(fn)
        async def wrapper(ctx: ToolContext, *args: Any, **kwargs: Any) -> Any:
            db_user = (
                await ctx.db.execute(select(User).where(User.id == ctx.user.id))
            ).scalar_one_or_none()
            if not db_user or not db_user.is_active or db_user.role != UserRole.ADMIN:
                role_val = db_user.role.value if db_user else ctx.user.role.value
                ctx.db.add(
                    ActivityLog(
                        actor_type="agent",
                        actor_id=ctx.agent_name,
                        actor_role=role_val,
                        action=f"agent_tool_denied:{tool_name}",
                        entity_type="tool",
                        entity_id=tool_name,
                        details_json={
                            "acting_for": ctx.user.id,
                            "agent_run_id": ctx.run_id,
                            "tool": tool_name,
                            "reason": "Only admins can do this",
                        },
                    )
                )
                await ctx.db.commit()
                raise PermissionDenied("Only admins can do this")

            result = await fn(ctx, *args, **kwargs)
            ctx.db.add(
                ActivityLog(
                    actor_type="agent",
                    actor_id=ctx.agent_name,
                    actor_role=db_user.role.value,
                    action=f"agent_tool:{tool_name}",
                    entity_type="tool",
                    entity_id=tool_name,
                    details_json={
                        "acting_for": ctx.user.id,
                        "agent_run_id": ctx.run_id,
                        "tool": tool_name,
                        "args": _sanitize_for_log(kwargs),
                    },
                )
            )
            await ctx.db.commit()
            return result

        return wrapper

    return decorator


def _safe_user_dict(u: User, article_count: int = 0) -> Dict[str, Any]:
    return {
        "id": u.id,
        "full_name": nh3.clean(u.full_name or "", tags=set()),
        "email": nh3.clean(u.email or "", tags=set()),
        "role": u.role.value,
        "is_active": bool(u.is_active),
        "created_at": u.created_at.isoformat() if u.created_at else None,
        "article_count": int(article_count),
    }


async def _article_counts_for_users(ctx: ToolContext, user_ids: List[str]) -> Dict[str, int]:
    if not user_ids:
        return {}
    rows = (
        await ctx.db.execute(
            select(Content.author_id, func.count(Content.id))
            .where(Content.author_id.in_(user_ids), Content.is_deleted.is_(False))
            .group_by(Content.author_id)
        )
    ).all()
    return {uid: int(cnt) for uid, cnt in rows}


async def _resolve_user_target(
    ctx: ToolContext, user_id_or_email: str
) -> Dict[str, Any]:
    """Resolve user by exact id/email or partial name/email, returning ambiguity choices if >1."""
    q = (user_id_or_email or "").strip()
    if not q:
        raise ValidationError("Please specify a user email, ID, or name.")

    exact = (
        await ctx.db.execute(
            select(User).where(
                or_(User.id == q, func.lower(User.email) == q.lower())
            )
        )
    ).scalar_one_or_none()
    if exact:
        return {"status": "ok", "user": exact}

    pattern = f"%{q.lower()}%"
    matches = (
        await ctx.db.execute(
            select(User)
            .where(
                or_(
                    func.lower(User.full_name).like(pattern),
                    func.lower(User.email).like(pattern),
                )
            )
            .order_by(User.full_name.asc())
            .limit(10)
        )
    ).scalars().all()
    if not matches:
        raise NotFoundError("User", q)
    if len(matches) == 1:
        return {"status": "ok", "user": matches[0]}
    counts = await _article_counts_for_users(ctx, [u.id for u in matches])
    return {
        "status": "ambiguous",
        "matches": [_safe_user_dict(u, counts.get(u.id, 0)) for u in matches],
    }


@require_admin_from_db("list_users")
async def list_users(
    ctx: ToolContext,
    role: Optional[str] = None,
    search: Optional[str] = None,
    active: Optional[bool] = None,
    limit: int = 50,
) -> Dict[str, Any]:
    capped_limit = max(1, min(int(limit or 50), 50))
    stmt = select(User).order_by(User.created_at.desc())
    if role:
        r_low = role.strip().lower()
        if r_low in ("author", "authors"):
            r_low = "user"
        elif r_low in ("editors",):
            r_low = "editor"
        elif r_low in ("admins",):
            r_low = "admin"
        try:
            stmt = stmt.where(User.role == UserRole(r_low))
        except ValueError:
            raise ValidationError(f"Unknown role filter '{role}'.")
    if active is not None:
        stmt = stmt.where(User.is_active.is_(bool(active)))
    if search and search.strip():
        pat = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(func.lower(User.full_name).like(pat), func.lower(User.email).like(pat))
        )

    users = (await ctx.db.execute(stmt.limit(capped_limit))).scalars().all()
    counts = await _article_counts_for_users(ctx, [u.id for u in users])
    rows = [_safe_user_dict(u, counts.get(u.id, 0)) for u in users]
    return {"rows": rows, "total": len(rows)}


@require_admin_from_db("get_user")
async def get_user(
    ctx: ToolContext,
    user_id_or_email: str,
) -> Dict[str, Any]:
    res = await _resolve_user_target(ctx, user_id_or_email)
    if res["status"] == "ambiguous":
        return res
    u: User = res["user"]
    counts = await _article_counts_for_users(ctx, [u.id])
    rc_rows = (
        await ctx.db.execute(
            select(RoleChange)
            .where(RoleChange.target_user_id == u.id)
            .order_by(RoleChange.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    data = _safe_user_dict(u, counts.get(u.id, 0))
    data["recent_role_changes"] = [
        {
            "id": rc.id,
            "old_role": rc.old_role,
            "new_role": rc.new_role,
            "changed_by": rc.changed_by,
            "created_at": rc.created_at.isoformat() if rc.created_at else None,
        }
        for rc in rc_rows
    ]
    return {"status": "ok", "user": data}


@require_admin_from_db("change_user_role")
async def change_user_role(
    ctx: ToolContext,
    user_id_or_email: Optional[str] = None,
    new_role: str = "editor",
    user_ids_or_emails: Optional[List[str]] = None,
) -> Dict[str, Any]:
    norm_role = (new_role or "").strip().lower()
    if norm_role == "author":
        norm_role = "user"
    if norm_role not in ("user", "editor"):
        return {
            "status": "blocked",
            "reason": "Target role must be 'user' (author) or 'editor'. The admin role cannot be granted by an agent.",
        }

    raw_targets = list(user_ids_or_emails or [])
    if user_id_or_email and user_id_or_email not in raw_targets:
        raw_targets.append(user_id_or_email)
    if not raw_targets:
        raise ValidationError("Please specify which user's role to change.")
    if len(raw_targets) > MAX_BULK_TARGETS:
        return {
            "status": "blocked",
            "reason": f"Bulk role changes are limited to {MAX_BULK_TARGETS} users per action.",
        }

    resolved_users: List[User] = []
    seen_ids = set()
    for t in raw_targets:
        res = await _resolve_user_target(ctx, t)
        if res["status"] == "ambiguous":
            return res
        u: User = res["user"]
        if u.id in seen_ids:
            continue
        if u.id == ctx.user.id:
            return {
                "status": "blocked",
                "reason": "An admin cannot change their own role.",
            }
        if u.role == UserRole.ADMIN:
            return {
                "status": "blocked",
                "reason": "The admin account cannot be demoted or modified.",
            }
        seen_ids.add(u.id)
        resolved_users.append(u)

    role_label = "Editor" if norm_role == "editor" else "Author"
    if len(resolved_users) == 1:
        u = resolved_users[0]
        old_label = "Editor" if u.role == UserRole.EDITOR else "Author"
        summary = f"Change {nh3.clean(u.full_name, tags=set())} ({u.email}) from {old_label} to {role_label}"
    else:
        names = ", ".join(nh3.clean(u.full_name, tags=set()) for u in resolved_users)
        summary = f"Change {len(resolved_users)} users ({names}) to {role_label}"

    targets_payload = [
        {
            "user_id": u.id,
            "full_name": nh3.clean(u.full_name or "", tags=set()),
            "email": nh3.clean(u.email or "", tags=set()),
            "old_role": u.role.value,
            "new_role": norm_role,
        }
        for u in resolved_users
    ]
    now = datetime.now(timezone.utc)
    pending = AgentPendingAction(
        id=str(uuid.uuid4()),
        run_id=ctx.run_id or str(uuid.uuid4()),
        user_id=ctx.user.id,
        action="change_role",
        content_id=None,
        content_title=summary[:250],
        content_snapshot_hash="",
        publish_when_approved=False,
        status="awaiting_confirmation",
        payload_json={
            "targets": targets_payload,
            "new_role": norm_role,
            "summary": summary,
            "next_steps": "The affected user(s) will be notified and the role change will be recorded in RoleChange history and the activity log.",
        },
        expires_at=now + timedelta(minutes=15),
    )
    ctx.db.add(pending)
    await ctx.db.commit()
    await ctx.db.refresh(pending)
    return {
        "status": "awaiting_confirmation",
        "pending_action_id": pending.id,
        "action": "change_role",
        "summary": summary,
        "targets": targets_payload,
    }


@require_admin_from_db("set_user_active")
async def set_user_active(
    ctx: ToolContext,
    user_id_or_email: str,
    active: bool,
) -> Dict[str, Any]:
    res = await _resolve_user_target(ctx, user_id_or_email)
    if res["status"] == "ambiguous":
        return res
    u: User = res["user"]
    if u.id == ctx.user.id:
        return {"status": "blocked", "reason": "An admin cannot deactivate themselves."}
    if u.role == UserRole.ADMIN:
        return {"status": "blocked", "reason": "The admin account cannot be deactivated."}

    verb = "Activate" if active else "Deactivate"
    summary = f"{verb} {nh3.clean(u.full_name, tags=set())} ({u.email})"
    now = datetime.now(timezone.utc)
    pending = AgentPendingAction(
        id=str(uuid.uuid4()),
        run_id=ctx.run_id or str(uuid.uuid4()),
        user_id=ctx.user.id,
        action="set_active",
        content_id=None,
        content_title=summary[:250],
        content_snapshot_hash="",
        publish_when_approved=False,
        status="awaiting_confirmation",
        payload_json={
            "target_user_id": u.id,
            "full_name": nh3.clean(u.full_name or "", tags=set()),
            "email": nh3.clean(u.email or "", tags=set()),
            "active": bool(active),
            "summary": summary,
            "next_steps": "The user's account status will be updated, the user notified, and the change logged.",
        },
        expires_at=now + timedelta(minutes=15),
    )
    ctx.db.add(pending)
    await ctx.db.commit()
    await ctx.db.refresh(pending)
    return {
        "status": "awaiting_confirmation",
        "pending_action_id": pending.id,
        "action": "set_active",
        "summary": summary,
    }


@require_admin_from_db("list_pending_approvals")
async def list_pending_approvals(
    ctx: ToolContext,
    author_query: Optional[str] = None,
    limit: int = 50,
) -> Dict[str, Any]:
    capped_limit = max(1, min(int(limit or 50), 50))
    stmt = (
        select(Approval, Content, User)
        .join(Content, Content.id == Approval.content_id)
        .join(User, User.id == Content.author_id)
        .where(
            Approval.status == ApprovalStatus.PENDING,
            Content.status == ContentStatus.PENDING_REVIEW,
            Content.is_deleted.is_(False),
        )
        .order_by(Approval.created_at.asc())
        .limit(capped_limit)
    )
    if author_query and author_query.strip():
        pat = f"%{author_query.strip().lower()}%"
        stmt = stmt.where(
            or_(func.lower(User.full_name).like(pat), func.lower(User.email).like(pat))
        )
    rows = (await ctx.db.execute(stmt)).all()
    items = [
        {
            "approval_id": appr.id,
            "content_id": content.id,
            "title": nh3.clean(content.title or "", tags=set()),
            "author_id": author.id,
            "author_name": nh3.clean(author.full_name or "", tags=set()),
            "author_email": nh3.clean(author.email or "", tags=set()),
            "submitted_at": appr.created_at.isoformat() if appr.created_at else None,
            "has_cover_thumbnail": bool((content.cover_image_url or "").strip()),
        }
        for appr, content, author in rows
    ]
    return {"rows": items, "total": len(items)}


@require_admin_from_db("approve_article")
async def approve_article(
    ctx: ToolContext,
    content_id: Optional[str] = None,
    content_ids: Optional[List[str]] = None,
    title_query: Optional[str] = None,
    author_query: Optional[str] = None,
) -> Dict[str, Any]:
    stmt = (
        select(Approval, Content, User)
        .join(Content, Content.id == Approval.content_id)
        .join(User, User.id == Content.author_id)
        .where(
            Approval.status == ApprovalStatus.PENDING,
            Content.status == ContentStatus.PENDING_REVIEW,
            Content.is_deleted.is_(False),
        )
        .order_by(Approval.created_at.asc())
    )
    ids = [cid for cid in (content_ids or []) if cid]
    if content_id and content_id not in ids:
        ids.append(content_id)
    if ids:
        stmt = stmt.where(Content.id.in_(ids))
    elif title_query and title_query.strip():
        stmt = stmt.where(func.lower(Content.title).like(f"%{title_query.strip().lower()}%"))
    elif author_query and author_query.strip():
        pat = f"%{author_query.strip().lower()}%"
        stmt = stmt.where(
            or_(func.lower(User.full_name).like(pat), func.lower(User.email).like(pat))
        )

    rows = (await ctx.db.execute(stmt)).all()
    if not rows:
        return {"status": "blocked", "reason": "No matching articles are currently pending review."}

    own_rows = [content for _, content, _ in rows if content.author_id == ctx.user.id]
    if own_rows:
        return {
            "status": "blocked",
            "reason": "An admin cannot approve an article they authored themselves.",
        }

    if len(rows) > MAX_BULK_TARGETS:
        return {
            "status": "blocked",
            "reason": f"Bulk approvals are limited to {MAX_BULK_TARGETS} articles per action.",
        }

    articles_payload = [
        {
            "approval_id": appr.id,
            "content_id": content.id,
            "title": nh3.clean(content.title or "", tags=set()),
            "author_name": nh3.clean(author.full_name or "", tags=set()),
        }
        for appr, content, author in rows
    ]
    approval_ids = [a["approval_id"] for a in articles_payload]
    first_content = rows[0][1]
    if len(rows) == 1:
        summary = f"Approve '{articles_payload[0]['title']}' by {articles_payload[0]['author_name']}"
    else:
        summary = f"Approve {len(rows)} pending articles ({articles_payload[0]['title']}, ...)"

    now = datetime.now(timezone.utc)
    pending = AgentPendingAction(
        id=str(uuid.uuid4()),
        run_id=ctx.run_id or str(uuid.uuid4()),
        user_id=ctx.user.id,
        action="approve",
        content_id=first_content.id,
        content_title=summary[:250],
        content_snapshot_hash="",
        publish_when_approved=False,
        status="awaiting_confirmation",
        payload_json={
            "approval_ids": approval_ids,
            "articles": articles_payload,
            "summary": summary,
            "next_steps": "The article(s) will be approved, the author(s) notified, and the approval logged.",
        },
        expires_at=now + timedelta(minutes=15),
    )
    ctx.db.add(pending)
    await ctx.db.commit()
    await ctx.db.refresh(pending)
    return {
        "status": "awaiting_confirmation",
        "pending_action_id": pending.id,
        "action": "approve",
        "content_id": first_content.id,
        "content_title": summary[:250],
        "summary": summary,
        "count": len(approval_ids),
    }


@require_admin_from_db("reject_article")
async def reject_article(
    ctx: ToolContext,
    content_id: Optional[str] = None,
    title_query: Optional[str] = None,
    reason: str = "",
) -> Dict[str, Any]:
    clean_reason = nh3.clean((reason or "").strip(), tags=set())
    if len(clean_reason) < 3:
        raise ValidationError("Rejection reason must be at least 3 characters.")

    stmt = (
        select(Approval, Content, User)
        .join(Content, Content.id == Approval.content_id)
        .join(User, User.id == Content.author_id)
        .where(
            Approval.status == ApprovalStatus.PENDING,
            Content.status == ContentStatus.PENDING_REVIEW,
            Content.is_deleted.is_(False),
        )
        .order_by(Approval.created_at.asc())
    )
    if content_id:
        stmt = stmt.where(Content.id == content_id)
    elif title_query and title_query.strip():
        stmt = stmt.where(func.lower(Content.title).like(f"%{title_query.strip().lower()}%"))
    else:
        raise ValidationError("Please specify which pending article to reject.")

    rows = (await ctx.db.execute(stmt.limit(5))).all()
    if not rows:
        return {"status": "blocked", "reason": "No matching pending article found to reject."}
    if len(rows) > 1:
        return {
            "status": "ambiguous",
            "matches": [
                {
                    "approval_id": appr.id,
                    "content_id": c.id,
                    "title": nh3.clean(c.title or "", tags=set()),
                    "author_name": nh3.clean(u.full_name or "", tags=set()),
                }
                for appr, c, u in rows
            ],
        }

    appr, content, author = rows[0]
    if content.author_id == ctx.user.id:
        return {
            "status": "blocked",
            "reason": "An admin cannot reject an article they authored themselves.",
        }

    summary = f"Reject '{nh3.clean(content.title, tags=set())}' (reason: {clean_reason})"
    now = datetime.now(timezone.utc)
    pending = AgentPendingAction(
        id=str(uuid.uuid4()),
        run_id=ctx.run_id or str(uuid.uuid4()),
        user_id=ctx.user.id,
        action="reject",
        content_id=content.id,
        content_title=summary[:250],
        content_snapshot_hash="",
        publish_when_approved=False,
        status="awaiting_confirmation",
        reason=clean_reason,
        payload_json={
            "approval_id": appr.id,
            "content_id": content.id,
            "title": nh3.clean(content.title or "", tags=set()),
            "author_name": nh3.clean(author.full_name or "", tags=set()),
            "reason": clean_reason,
            "summary": summary,
            "next_steps": "The article will be rejected, the author notified with your reason, and the decision logged.",
        },
        expires_at=now + timedelta(minutes=15),
    )
    ctx.db.add(pending)
    await ctx.db.commit()
    await ctx.db.refresh(pending)
    return {
        "status": "awaiting_confirmation",
        "pending_action_id": pending.id,
        "action": "reject",
        "content_id": content.id,
        "content_title": summary[:250],
        "summary": summary,
    }
