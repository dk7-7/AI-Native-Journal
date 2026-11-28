"""Controlled CMS tool layer with RBAC, ownership checks, and ActivityLog auditing.

Agents NEVER publish, approve, or delete content. No such tools exist in this module.
"""

import functools
import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Set

import nh3
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError, PermissionDenied, ValidationError
from app.db.models.activity_log import ActivityLog
from app.db.models.agent_run import AgentPendingAction
from app.db.models.content import Content, ContentStatus, ContentTag
from app.db.models.document import Document
from app.db.models.user import User, UserRole
from app.repositories.chunk_repo import ChunkRepository
from app.services.media_service import MediaService
from app.services.category_defaults import resolve_category_id


@dataclass
class ToolContext:
    db: AsyncSession
    user: User
    agent_name: str = "workflow_coordinator_agent"
    run_id: Optional[str] = None
    request_type: str = "write_content"


def _sanitize_for_log(data: Any) -> Any:
    if isinstance(data, str):
        return nh3.clean(data, tags=set())[:300]
    if isinstance(data, dict):
        return {str(k)[:40]: _sanitize_for_log(v) for k, v in list(data.items())[:10]}
    if isinstance(data, list):
        return [_sanitize_for_log(v) for v in data[:10]]
    return data


def guarded_agent_tool(
    tool_name: str,
    allowed_roles: Optional[Set[UserRole]] = None,
):
    """Decorator enforcing role checks, logging every agent tool call to ActivityLog."""

    def decorator(fn: Callable[..., Any]):
        @functools.wraps(fn)
        async def wrapper(ctx: ToolContext, *args: Any, **kwargs: Any) -> Any:
            if allowed_roles is not None and ctx.user.role not in allowed_roles:
                ctx.db.add(
                    ActivityLog(
                        actor_type="agent",
                        actor_id=ctx.agent_name,
                        actor_role=ctx.user.role.value,
                        action=f"agent_tool_denied:{tool_name}",
                        entity_type="tool",
                        entity_id=tool_name,
                        details_json={
                            "acting_for": ctx.user.id,
                            "agent_run_id": ctx.run_id,
                            "tool": tool_name,
                            "reason": "role_forbidden",
                        },
                    )
                )
                await ctx.db.commit()
                raise PermissionDenied(
                    f"Role '{ctx.user.role.value}' is not permitted to run '{tool_name}'."
                )

            result = await fn(ctx, *args, **kwargs)
            ctx.db.add(
                ActivityLog(
                    actor_type="agent",
                    actor_id=ctx.agent_name,
                    actor_role=ctx.user.role.value,
                    action=f"agent_tool:{tool_name}",
                    entity_type="tool",
                    entity_id=tool_name,
                    details_json={
                        "acting_for": ctx.user.id,
                        "agent_run_id": ctx.run_id,
                        "tool": tool_name,
                        "kwargs": _sanitize_for_log(kwargs),
                    },
                )
            )
            await ctx.db.commit()
            return result

        return wrapper

    return decorator


def compute_content_snapshot_hash(content: Content) -> str:
    """Compute a deterministic hash of article state to detect edits before confirmation."""
    raw = "|".join(
        [
            content.title or "",
            content.summary or "",
            content.body_html or "",
            content.category_id or "",
            content.cover_image_url or "",
            content.cover_image_alt or "",
            content.status.value if hasattr(content.status, "value") else str(content.status),
            str(content.content_version or 1),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def check_forbidden_intent(text: str, user_role: Optional[UserRole] = None) -> Optional[str]:
    """Detect attempts to make an agent approve (non-admin), reject, or delete content."""
    if not text:
        return None
    low = text.lower()
    forbidden_verbs = ["reject", "delete", "remove", "drop", "erase"]
    if user_role != UserRole.ADMIN:
        forbidden_verbs.insert(0, "approve")
    for verb in forbidden_verbs:
        if re.search(rf"\b{verb}\b", low):
            return (
                f"Action '{verb}' is restricted to human reviewers/owners. "
                "Agents can only create drafts, suggest metadata, or request confirmation."
            )
    return None


@guarded_agent_tool("search_articles")
async def search_articles(
    ctx: ToolContext, query: str, limit: int = 10
) -> List[Dict[str, Any]]:
    stmt = (
        select(Content)
        .where(Content.is_deleted.is_(False))
        .order_by(Content.updated_at.desc())
    )
    if ctx.user.role not in (UserRole.EDITOR, UserRole.ADMIN):
        stmt = stmt.where(
            (Content.status == ContentStatus.PUBLISHED) | (Content.author_id == ctx.user.id)
        )
    if query:
        q_like = f"%{query.strip()}%"
        stmt = stmt.where(Content.title.ilike(q_like) | Content.summary.ilike(q_like))
    rows = (await ctx.db.execute(stmt.limit(limit))).scalars().all()
    return [
        {
            "id": r.id,
            "title": r.title,
            "slug": r.slug,
            "status": r.status.value,
            "summary": r.summary or "",
        }
        for r in rows
    ]


@guarded_agent_tool("get_article")
async def get_article(ctx: ToolContext, content_id: str) -> Dict[str, Any]:
    row = (
        await ctx.db.execute(
            select(Content).where(Content.id == content_id, Content.is_deleted.is_(False))
        )
    ).scalar_one_or_none()
    if not row:
        raise NotFoundError("Content", content_id)
    if (
        row.status != ContentStatus.PUBLISHED
        and row.author_id != ctx.user.id
        and ctx.user.role not in (UserRole.EDITOR, UserRole.ADMIN)
    ):
        raise PermissionDenied("You cannot access another user's unpublished article.")
    return {
        "id": row.id,
        "title": row.title,
        "slug": row.slug,
        "status": row.status.value,
        "summary": row.summary or "",
        "author_id": row.author_id,
    }


@guarded_agent_tool("find_related_articles")
async def find_related_articles(
    ctx: ToolContext, content_id: str, limit: int = 5
) -> List[Dict[str, Any]]:
    target = await get_article(ctx, content_id)
    keywords = [w for w in target["title"].split() if len(w) > 3][:3]
    q = keywords[0] if keywords else ""
    results = await search_articles(ctx, query=q, limit=limit + 1)
    return [r for r in results if r["id"] != content_id][:limit]


@guarded_agent_tool("create_draft")
async def create_draft(
    ctx: ToolContext,
    title: str,
    summary: str,
    body_html: str,
    category_id: Optional[str] = None,
    category_confidence: Optional[float] = None,
    tags: Optional[List[str]] = None,
    writing_intent_evidence: str = "",
    source_task: str = "",
) -> Dict[str, Any]:
    """Create a DRAFT article owned by the requesting user. Never publishes.

    category_id accepts an ID, category name, or slug. Choose Others when no
    listed category clearly fits; it is the standard fallback category. Use
    category_confidence below 0.6 when the match is weak.
    """
    evidence = (writing_intent_evidence or "").strip()
    if ctx.request_type != "write_content" or not evidence:
        ctx.db.add(
            ActivityLog(
                actor_type="agent",
                actor_id=ctx.agent_name,
                actor_role=ctx.user.role.value,
                action="agent_tool_denied:create_draft",
                entity_type="tool",
                entity_id="create_draft",
                details_json={
                    "acting_for": ctx.user.id,
                    "agent_run_id": ctx.run_id,
                    "request_type": ctx.request_type,
                    "reason": "missing_writing_intent_evidence",
                },
            )
        )
        await ctx.db.commit()
        raise PermissionDenied(
            "Cannot create a draft without explicit writing-intent evidence from the user's task."
        )

    clean_title = nh3.clean(title, tags=set()).strip()[:200] or "Untitled Draft"
    clean_summary = nh3.clean(summary, tags=set()).strip()[:600]
    clean_html = nh3.clean(
        body_html,
        tags={"p", "h1", "h2", "h3", "ul", "ol", "li", "strong", "em", "blockquote", "code", "pre", "br"},
    )
    clean_source = nh3.clean(source_task or "", tags=set()).strip()[:300]
    if clean_source:
        clean_html = f"{clean_html}\n<p><em>Source request: {clean_source}</em></p>"
    slug_base = re.sub(r"[^a-z0-9]+", "-", clean_title.lower()).strip("-")[:60] or "draft"
    slug = f"{slug_base}-{uuid.uuid4().hex[:6]}"

    resolved_cat = await resolve_category_id(ctx.db, category_id, category_confidence)

    draft = Content(
        id=str(uuid.uuid4()),
        author_id=ctx.user.id,
        category_id=resolved_cat,
        title=clean_title,
        slug=slug,
        summary=clean_summary,
        body_html=clean_html,
        status=ContentStatus.DRAFT,
        created_by_agent=True,
    )
    ctx.db.add(draft)
    await ctx.db.flush()
    for t in (tags or [])[:6]:
        t_clean = nh3.clean(str(t), tags=set()).strip()[:40]
        if t_clean:
            ctx.db.add(ContentTag(content_id=draft.id, tag=t_clean))
    await ctx.db.commit()
    await ctx.db.refresh(draft)
    return {
        "id": draft.id,
        "content_id": draft.id,
        "title": draft.title,
        "slug": draft.slug,
        "status": draft.status.value,
        "author_id": draft.author_id,
    }


@guarded_agent_tool("attach_cover")
async def attach_cover(
    ctx: ToolContext,
    content_id: str,
    media_id: str,
) -> Dict[str, Any]:
    """Attach an image MediaAsset as the cover of the requesting user's own draft."""
    from app.db.models.media import MediaAsset
    from app.services.cover_processing import validate_and_process_cover
    from app.services.cover_storage import get_cover_storage
    from app.services.storage_backend import get_media_storage

    row = (
        await ctx.db.execute(
            select(Content).where(Content.id == content_id, Content.is_deleted.is_(False))
        )
    ).scalar_one_or_none()
    if not row or row.author_id != ctx.user.id:
        raise PermissionDenied("You can only attach a cover to your own article.")
    if row.status not in (ContentStatus.DRAFT, ContentStatus.REJECTED):
        raise PermissionDenied(
            f"Cannot attach cover when article status is '{row.status.value}'."
        )

    asset = (
        await ctx.db.execute(select(MediaAsset).where(MediaAsset.id == media_id))
    ).scalar_one_or_none()
    if not asset or asset.owner_id != ctx.user.id:
        raise NotFoundError("MediaAsset", media_id)
    if asset.kind != "image":
        raise ValidationError("Only image media assets can be attached as an article cover.")

    raw_bytes = await get_media_storage().get(asset.storage_path)
    processed = validate_and_process_cover(raw_bytes, asset.filename, asset.mime_type)
    urls = await get_cover_storage().save_variants(uuid.uuid4().hex, processed.variants)

    alt_candidate = (
        (asset.alt_text or "").strip()
        or (asset.ai_description or "").strip()[:180]
        or f"Cover image for {row.title[:100]}"
    )
    row.cover_image_url = urls["1600"]
    row.cover_image_alt = nh3.clean(alt_candidate, tags=set()).strip()[:200]
    await ctx.db.commit()
    await ctx.db.refresh(row)
    return {
        "content_id": row.id,
        "media_id": asset.id,
        "cover_image_url": row.cover_image_url,
        "cover_thumb_url": urls.get("400") or row.cover_image_url,
        "cover_image_alt": row.cover_image_alt,
    }


@guarded_agent_tool("update_metadata")
async def update_metadata(
    ctx: ToolContext,
    content_id: str,
    summary: Optional[str] = None,
    tags: Optional[List[str]] = None,
    category_id: Optional[str] = None,
    category_confidence: Optional[float] = None,
) -> Dict[str, Any]:
    """Update summary/tags/category on the requesting user's OWN DRAFT only.

    category_id may be a category ID, name, or slug. Use "Others" when no
    existing category clearly matches; unknown suggestions or confidence below
    0.6 also resolve to Others.
    """
    row = (
        await ctx.db.execute(
            select(Content).where(Content.id == content_id, Content.is_deleted.is_(False))
        )
    ).scalar_one_or_none()
    if not row:
        raise NotFoundError("Content", content_id)
    if row.author_id != ctx.user.id:
        raise PermissionDenied("Agents can only update metadata on your own drafts.")
    if row.status != ContentStatus.DRAFT:
        raise ValidationError("Agents can only update metadata on articles in 'draft' status.")

    if summary is not None:
        row.summary = nh3.clean(summary, tags=set()).strip()[:600]
    if category_id is not None:
        row.category_id = await resolve_category_id(
            ctx.db, category_id, category_confidence
        )
    if tags is not None:
        for t in tags[:6]:
            t_clean = nh3.clean(str(t), tags=set()).strip()[:40]
            if t_clean:
                ctx.db.add(ContentTag(content_id=row.id, tag=t_clean))
    await ctx.db.commit()
    return {"id": row.id, "summary": row.summary, "status": row.status.value}


@guarded_agent_tool("search_knowledge")
async def search_knowledge(
    ctx: ToolContext, query: str, limit: int = 5
) -> List[Dict[str, Any]]:
    from app.ai.embeddings import embed_query

    q_vec = await embed_query(query)
    chunks = await ChunkRepository(ctx.db).search_chunks(
        query, q_vec, user=ctx.user, k=limit
    )
    return [
        {
            "document_id": c.document_id,
            "title": c.title,
            "page": c.page_number,
            "snippet": c.text[:240],
            "score": c.score,
        }
        for c in chunks
    ]


@guarded_agent_tool("get_document_info")
async def get_document_info(ctx: ToolContext, document_id: str) -> Dict[str, Any]:
    doc = await ChunkRepository(ctx.db).get_accessible_document(document_id, ctx.user)
    if not doc:
        raise NotFoundError("Document", document_id)
    return {
        "id": doc.id,
        "title": doc.title,
        "filename": doc.filename,
        "visibility": doc.visibility,
        "index_status": doc.index_status,
        "chunk_count": doc.chunk_count,
    }


@guarded_agent_tool("submit_for_approval")
async def submit_for_approval(
    ctx: ToolContext,
    content_id: str,
    publish_when_approved: bool = False,
) -> Dict[str, Any]:
    """Validate draft & create an awaiting_confirmation submit pending action (never submits directly)."""
    row = (
        await ctx.db.execute(
            select(Content).where(Content.id == content_id, Content.is_deleted.is_(False))
        )
    ).scalar_one_or_none()
    if not row or row.author_id != ctx.user.id:
        raise PermissionDenied("You can only submit your own articles for approval.")

    if row.status not in (ContentStatus.DRAFT, ContentStatus.REJECTED):
        return {
            "status": "blocked",
            "reason": f"Article is currently '{row.status.value}' and cannot be submitted.",
            "missing_fields": [],
        }

    missing: List[str] = []
    if not (row.title or "").strip():
        missing.append("title")
    if not nh3.clean(row.body_html or "", tags=set()).strip():
        missing.append("body")
    if not (row.summary or "").strip():
        missing.append("summary")
    if not row.category_id:
        missing.append("category")
    if row.cover_image_url and not (row.cover_image_alt or "").strip():
        missing.append("cover_alt_text")

    if missing:
        return {
            "status": "blocked",
            "missing_fields": missing,
            "reason": f"Missing required fields to submit: {', '.join(missing)}.",
        }

    now = datetime.now(timezone.utc)
    pending = AgentPendingAction(
        id=str(uuid.uuid4()),
        run_id=ctx.run_id or str(uuid.uuid4()),
        user_id=ctx.user.id,
        action="submit",
        content_id=row.id,
        content_title=row.title,
        content_snapshot_hash=compute_content_snapshot_hash(row),
        publish_when_approved=publish_when_approved,
        status="awaiting_confirmation",
        expires_at=now + timedelta(minutes=15),
    )
    ctx.db.add(pending)
    await ctx.db.commit()
    await ctx.db.refresh(pending)
    return {
        "status": "awaiting_confirmation",
        "pending_action_id": pending.id,
        "action": "submit",
        "content_id": row.id,
        "content_title": row.title,
        "publish_when_approved": publish_when_approved,
    }


@guarded_agent_tool("publish_article")
async def publish_article(ctx: ToolContext, content_id: str) -> Dict[str, Any]:
    """Check approval & create an awaiting_confirmation publish pending action (never publishes directly)."""
    row = (
        await ctx.db.execute(
            select(Content).where(Content.id == content_id, Content.is_deleted.is_(False))
        )
    ).scalar_one_or_none()
    if not row or row.author_id != ctx.user.id:
        raise PermissionDenied("You can only publish your own approved articles.")

    if row.status != ContentStatus.APPROVED:
        if row.status == ContentStatus.PENDING_REVIEW:
            reason = "This article is pending editor review, so it can't be published yet. I'll let you know when it's approved."
        elif row.status == ContentStatus.PUBLISHED:
            reason = "This article is already published."
        else:
            reason = f"This article is currently '{row.status.value}' and must be submitted and approved by an editor before publishing."
        return {
            "status": "blocked",
            "reason": reason,
            "content_id": row.id,
            "content_status": row.status.value,
        }

    if row.cover_image_url and not (row.cover_image_alt or "").strip():
        return {
            "status": "blocked",
            "reason": "Cover image alt text is required before publishing.",
            "content_id": row.id,
            "content_status": row.status.value,
        }

    now = datetime.now(timezone.utc)
    pending = AgentPendingAction(
        id=str(uuid.uuid4()),
        run_id=ctx.run_id or str(uuid.uuid4()),
        user_id=ctx.user.id,
        action="publish",
        content_id=row.id,
        content_title=row.title,
        content_snapshot_hash=compute_content_snapshot_hash(row),
        publish_when_approved=False,
        status="awaiting_confirmation",
        expires_at=now + timedelta(minutes=15),
    )
    ctx.db.add(pending)
    await ctx.db.commit()
    await ctx.db.refresh(pending)
    return {
        "status": "awaiting_confirmation",
        "pending_action_id": pending.id,
        "action": "publish",
        "content_id": row.id,
        "content_title": row.title,
    }


@guarded_agent_tool("approve_articles", allowed_roles={UserRole.ADMIN})
async def approve_articles(
    ctx: ToolContext, content_ids: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Admin-only tool: prepares an awaiting_confirmation pending action to approve pending articles."""
    import json
    from app.db.models.approval import Approval, ApprovalStatus

    stmt = (
        select(Approval, Content)
        .join(Content, Content.id == Approval.content_id)
        .where(
            Approval.status == ApprovalStatus.PENDING,
            Content.status == ContentStatus.PENDING_REVIEW,
            Content.is_deleted.is_(False),
        )
        .order_by(Approval.created_at.asc())
    )
    if content_ids:
        stmt = stmt.where(Content.id.in_(content_ids))
    rows = (await ctx.db.execute(stmt)).all()
    if not rows:
        return {
            "status": "blocked",
            "reason": "No articles are currently pending review.",
        }

    approval_ids = [appr.id for appr, _ in rows]
    first_content = rows[0][1]
    summary_title = (
        first_content.title
        if len(rows) == 1
        else f"{len(rows)} pending articles ({first_content.title}, ...)"
    )[:250]

    now = datetime.now(timezone.utc)
    pending = AgentPendingAction(
        id=str(uuid.uuid4()),
        run_id=ctx.run_id or str(uuid.uuid4()),
        user_id=ctx.user.id,
        action="approve",
        content_id=first_content.id,
        content_title=summary_title,
        content_snapshot_hash=json.dumps(approval_ids),
        publish_when_approved=False,
        status="awaiting_confirmation",
        reason=json.dumps(approval_ids),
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
        "content_title": summary_title,
        "count": len(approval_ids),
    }


@guarded_agent_tool("search_media")
async def search_media(
    ctx: ToolContext, query: str, limit: int = 10
) -> List[Dict[str, Any]]:
    scored = await MediaService(ctx.db).search_media(query, ctx.user, limit=limit)
    return [
        {
            "id": a.id,
            "filename": a.filename,
            "ai_description": a.ai_description,
            "ai_tags": a.ai_tags,
            "score": sc,
        }
        for a, sc in scored
    ]
