import hashlib
import re
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

import nh3
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import estimate_read_time, gemini_client, sanitize_html, strip_html
from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationError
from app.services.cover_processing import build_cover_srcset, validate_and_process_cover
from app.services.cover_storage import get_cover_storage
from app.db.models.approval import Approval, ApprovalStatus
from app.db.models.category import Category
from app.db.models.content import Content, ContentStatus
from app.db.models.user import User, UserRole
from app.repositories.approval_repo import ApprovalRepository
from app.repositories.category_repo import CategoryRepository
from app.repositories.content_repo import ContentRepository
from app.services.category_defaults import get_others_category, resolve_category_id
from app.schemas.content import (
    CategoryCreate,
    CategoryUpdate,
    ContentCreate,
    ContentOut,
    ContentUpdate,
)
from app.services.activity_service import ActivityService
from app.services.permissions import assert_owner, check_transition_permission


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9\s-]", "", text.lower()).strip()
    s = re.sub(r"[\s_-]+", "-", s)
    return s or f"item-{uuid.uuid4().hex[:6]}"


def compute_content_hash(title: str, body_html: str) -> str:
    return hashlib.sha256(f"{title}\n{body_html}".encode("utf-8")).hexdigest()


def to_content_out(item: Content, rejection_reason: Optional[str] = None) -> ContentOut:
    return ContentOut(
        id=item.id,
        title=item.title,
        subtitle=item.subtitle,
        slug=item.slug,
        body_html=item.body_html,
        summary=item.summary,
        cover_image_url=item.cover_image_url,
        cover_image_alt=item.cover_image_alt,
        cover_image_caption=item.cover_image_caption,
        cover_image_width=item.cover_image_width,
        cover_image_height=item.cover_image_height,
        cover_image_blur=item.cover_image_blur,
        cover_image_credit=item.cover_image_credit,
        cover_image_srcset=build_cover_srcset(item.cover_image_url),
        status=item.status,
        category_id=item.category_id,
        author_id=item.author_id,
        created_by_agent=item.created_by_agent,
        view_count=item.view_count,
        read_time_minutes=item.read_time_minutes,
        content_version=item.content_version,
        content_hash=item.content_hash,
        rejection_reason=rejection_reason,
        ai_summary_bullets=item.ai_summary_bullets,
        created_at=item.created_at,
        updated_at=item.updated_at,
        published_at=item.published_at,
        published_by=item.published_by,
        tags=[t.tag for t in item.tags],
    )


class ContentService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.repo = ContentRepository(db)
        self.categories = CategoryRepository(db)
        self.approvals = ApprovalRepository(db)
        self.activity = ActivityService(db)

    async def _latest_rejection_reason(self, item: Content) -> Optional[str]:
        if item.status != ContentStatus.REJECTED:
            return None
        stmt = (
            select(Approval)
            .where(Approval.content_id == item.id, Approval.status == ApprovalStatus.REJECTED)
            .order_by(Approval.decided_at.desc())
            .limit(1)
        )
        appr = (await self.db.execute(stmt)).scalar_one_or_none()
        return appr.reviewer_notes if appr else None

    async def list_categories(self) -> List[Category]:
        return await self.categories.list_all()

    async def create_category(self, payload: CategoryCreate, actor: User) -> Category:
        if actor.role not in (UserRole.EDITOR, UserRole.ADMIN):
            raise PermissionDenied("Only editors or admin can manage categories")
        slug = slugify(payload.slug or payload.name)
        if await self.categories.get_by_slug(slug):
            raise ConflictError(f"Category slug '{slug}' already exists")
        cat = Category(name=payload.name, slug=slug, description=payload.description)
        await self.categories.create(cat)
        await self.activity.log(
            "user", actor.id, "category.create", "category", cat.id, {"name": cat.name}, actor_role=actor.role.value
        )
        await self.db.commit()
        return cat

    async def update_category(self, category_id: str, payload: CategoryUpdate, actor: User) -> Category:
        if actor.role not in (UserRole.EDITOR, UserRole.ADMIN):
            raise PermissionDenied("Only editors or admin can manage categories")
        cat = await self.categories.get_by_id(category_id)
        if not cat:
            raise NotFoundError("Category", category_id)
        if cat.slug == "others" and payload.name is not None and payload.name != cat.name:
            raise ValidationError("The Others category cannot be renamed.")
        if payload.name is not None:
            cat.name = payload.name
        if payload.description is not None:
            cat.description = payload.description
        await self.activity.log(
            "user", actor.id, "category.update", "category", cat.id, actor_role=actor.role.value
        )
        await self.db.commit()
        return cat

    async def delete_category(self, category_id: str, actor: User) -> None:
        if actor.role not in (UserRole.EDITOR, UserRole.ADMIN):
            raise PermissionDenied("Only editors or admin can manage categories")
        cat = await self.categories.get_by_id(category_id)
        if not cat:
            raise NotFoundError("Category", category_id)
        if cat.slug == "others":
            raise ValidationError("The Others category cannot be deleted.")
        fallback = await get_others_category(self.db)
        await self.db.execute(
            update(Content)
            .where(Content.category_id == cat.id)
            .values(category_id=fallback.id)
        )
        await self.categories.delete(cat)
        await self.activity.log(
            "user", actor.id, "category.delete", "category", category_id, actor_role=actor.role.value
        )
        await self.db.commit()

    async def list_content(
        self,
        actor: User,
        status: Optional[ContentStatus] = None,
        category_id: Optional[str] = None,
        search: Optional[str] = None,
        page: int = 1,
        size: int = 15,
    ) -> Tuple[List[ContentOut], int]:
        author_id: Optional[str] = None
        allowed_statuses: Optional[List[ContentStatus]] = None

        if actor.role == UserRole.USER:
            author_id = actor.id
        elif actor.role == UserRole.EDITOR:
            allowed_statuses = [
                ContentStatus.PENDING_REVIEW,
                ContentStatus.APPROVED,
                ContentStatus.PUBLISHED,
                ContentStatus.REJECTED,
            ]
            if status and status not in allowed_statuses:
                return [], 0

        items, total = await self.repo.list_paginated(
            status=status,
            allowed_statuses=allowed_statuses,
            author_id=author_id,
            category_id=category_id,
            search=search,
            page=page,
            size=size,
        )
        out = []
        for i in items:
            reason = await self._latest_rejection_reason(i)
            out.append(to_content_out(i, rejection_reason=reason))
        return out, total

    async def get_content(self, content_id: str, actor: User) -> ContentOut:
        item = await self.repo.get_by_id(content_id)
        if not item:
            raise NotFoundError("Content", content_id)

        if actor.role == UserRole.USER:
            if item.author_id != actor.id and item.status != ContentStatus.PUBLISHED:
                # Return 404 to avoid leaking existence of other users' drafts
                raise NotFoundError("Content", content_id)
        elif actor.role == UserRole.EDITOR:
            if item.status == ContentStatus.DRAFT and item.author_id != actor.id:
                raise NotFoundError("Content", content_id)

        reason = await self._latest_rejection_reason(item)
        return to_content_out(item, rejection_reason=reason)

    async def create_content(
        self,
        payload: ContentCreate,
        actor: User,
        created_by_agent: bool = False,
    ) -> ContentOut:
        if actor.role != UserRole.USER:
            raise PermissionDenied("Only users (authors) can create articles")

        base_slug = slugify(payload.slug or payload.title)
        slug = base_slug
        if await self.repo.get_by_slug(slug):
            slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"

        clean_html = sanitize_html(payload.body_html)
        item = Content(
            title=payload.title,
            subtitle=payload.subtitle,
            slug=slug,
            body_html=clean_html,
            summary=payload.summary,
            cover_image_url=payload.cover_image_url,
            cover_image_alt=nh3.clean(payload.cover_image_alt, tags=set()).strip() if payload.cover_image_alt else None,
            cover_image_caption=payload.cover_image_caption,
            cover_image_credit=nh3.clean(payload.cover_image_credit, tags=set()).strip() if payload.cover_image_credit else None,
            status=ContentStatus.DRAFT,
            category_id=await resolve_category_id(self.db, payload.category_id),
            author_id=actor.id,
            created_by_agent=created_by_agent,
            read_time_minutes=estimate_read_time(clean_html),
            content_version=1,
            content_hash=compute_content_hash(payload.title, clean_html),
        )
        created = await self.repo.create(item, payload.tags)
        await self.activity.log(
            actor_type="agent" if created_by_agent else "user",
            actor_id=actor.id,
            actor_role=actor.role.value,
            action="content.create_draft",
            entity_type="content",
            entity_id=created.id,
            details={"title": created.title, "created_by_agent": created_by_agent},
        )
        await self.db.commit()
        return to_content_out(created)

    async def update_content(
        self,
        content_id: str,
        payload: ContentUpdate,
        actor: User,
    ) -> ContentOut:
        item = await self.repo.get_by_id(content_id)
        if not item:
            raise NotFoundError("Content", content_id)

        if actor.role == UserRole.USER and item.author_id != actor.id:
            raise NotFoundError("Content", content_id)

        check_transition_permission(item, "edit", actor)

        if payload.title is not None:
            item.title = payload.title
        if payload.subtitle is not None:
            item.subtitle = payload.subtitle
        if payload.body_html is not None:
            item.body_html = sanitize_html(payload.body_html)
            item.read_time_minutes = estimate_read_time(item.body_html)
            await self.repo.add_version(item.id, item.body_html, actor.id)
        if payload.summary is not None:
            item.summary = payload.summary
        if payload.cover_image_url is not None:
            item.cover_image_url = payload.cover_image_url
        if payload.cover_image_alt is not None:
            item.cover_image_alt = nh3.clean(payload.cover_image_alt, tags=set()).strip()
        if payload.cover_image_caption is not None:
            item.cover_image_caption = payload.cover_image_caption
        if payload.cover_image_credit is not None:
            item.cover_image_credit = nh3.clean(payload.cover_image_credit, tags=set()).strip()
        if payload.category_id is not None:
            item.category_id = await resolve_category_id(self.db, payload.category_id)
        elif not item.category_id:
            item.category_id = (await get_others_category(self.db)).id
        if payload.tags is not None:
            await self.repo.replace_tags(item, payload.tags)

        # Editing resets approval and increments content_version (unpublish on edit)
        was_approved_or_published = item.status in (ContentStatus.APPROVED, ContentStatus.PUBLISHED)
        if item.status in (ContentStatus.APPROVED, ContentStatus.PUBLISHED, ContentStatus.REJECTED):
            item.status = ContentStatus.DRAFT
            item.published_at = None
            item.published_by = None

        item.content_version = (item.content_version or 1) + 1
        item.content_hash = compute_content_hash(item.title, item.body_html)
        item.updated_at = datetime.now(timezone.utc)
        from app.ai.cache import bump_corpus_version
        bump_corpus_version()

        await self.activity.log(
            "user",
            actor.id,
            "content.update",
            "content",
            item.id,
            {
                "title": item.title,
                "content_version": item.content_version,
                "approval_reset": was_approved_or_published,
            },
            actor_role=actor.role.value,
        )
        if was_approved_or_published:
            from app.services.notification_service import NotificationService

            await NotificationService(self.db).notify(
                [item.author_id],
                "article_reset",
                {"title": item.title},
                link=f"/content/{item.id}",
                entity_type="content",
                entity_id=item.id,
                actor_id=actor.id,
            )
        await self.db.commit()
        await self.db.refresh(item)
        return to_content_out(item)

    async def submit_for_approval(
        self, content_id: str, actor: User, by_agent: bool = False
    ) -> ContentOut:
        item = await self.repo.get_by_id(content_id)
        if not item:
            raise NotFoundError("Content", content_id)
        if actor.role == UserRole.USER and item.author_id != actor.id:
            raise NotFoundError("Content", content_id)

        check_transition_permission(item, "submit", actor)

        existing = await self.approvals.get_pending_for_content(item.id)
        if existing:
            raise ConflictError("Content already has a pending approval request")

        item.status = ContentStatus.PENDING_REVIEW
        item.updated_at = datetime.now(timezone.utc)

        approval = Approval(
            content_id=item.id,
            content_version=item.content_version,
            requested_by=actor.id,
            status=ApprovalStatus.PENDING,
        )
        await self.approvals.create(approval)
        await self.activity.log(
            actor_type="agent" if by_agent else "user",
            actor_id=actor.id,
            actor_role=actor.role.value,
            action="content.submit_for_review",
            entity_type="content",
            entity_id=item.id,
            details={"approval_id": approval.id, "content_version": item.content_version},
        )
        from app.services.notification_service import NotificationService

        await NotificationService(self.db).notify_role(
            [UserRole.EDITOR, UserRole.ADMIN],
            "article_submitted",
            {"actor_name": actor.full_name, "title": item.title},
            link="/approvals",
            entity_type="content",
            entity_id=item.id,
            actor_id=actor.id,
        )
        await self.db.commit()
        await self.db.refresh(item)
        return to_content_out(item)

    async def publish_content(
        self,
        content_id: str,
        actor: User,
        cover_image_alt: Optional[str] = None,
        cover_image_credit: Optional[str] = None,
    ) -> ContentOut:
        item = await self.repo.get_by_id(content_id)
        if not item:
            raise NotFoundError("Content", content_id)
        if actor.role == UserRole.USER and item.author_id != actor.id:
            raise NotFoundError("Content", content_id)

        check_transition_permission(item, "publish", actor)

        if cover_image_alt is not None and cover_image_alt.strip():
            item.cover_image_alt = nh3.clean(cover_image_alt, tags=set()).strip()[:140]
        if cover_image_credit is not None:
            item.cover_image_credit = nh3.clean(cover_image_credit, tags=set()).strip()[:120] or None

        if item.cover_image_url and not (item.cover_image_alt or "").strip():
            raise ValidationError(
                "Please add alt text for the cover image before publishing."
            )

        # Verify version-bound approval exists and matches current content_version
        stmt = (
            select(Approval)
            .where(
                Approval.content_id == item.id,
                Approval.status == ApprovalStatus.APPROVED,
            )
            .order_by(Approval.decided_at.desc())
            .limit(1)
        )
        latest_approval = (await self.db.execute(stmt)).scalar_one_or_none()
        if not latest_approval or latest_approval.content_version != item.content_version:
            raise ValidationError(
                "Approval version is stale or missing; please re-submit for review"
            )

        now = datetime.now(timezone.utc)
        item.status = ContentStatus.PUBLISHED
        item.published_at = now
        item.published_by = actor.id
        item.updated_at = now

        if not item.ai_summary_bullets:
            item.ai_summary_bullets = await gemini_client.generate_summary_bullets(
                item.title, item.body_html
            )
        if not item.embedding:
            item.embedding = await gemini_client.embed_text(
                f"{item.title} {item.summary or ''} {strip_html(item.body_html)}"
            )

        from app.ai.adk_agents import has_adk_credentials
        from app.ai.cache import bump_corpus_version
        from app.services.knowledge_service import KnowledgeService, run_index_published_article_task

        if not has_adk_credentials():
            await KnowledgeService(self.db).index_published_article(item)

        await self.activity.log(
            "user",
            actor.id,
            "content.publish",
            "content",
            item.id,
            {"title": item.title, "content_version": item.content_version},
            actor_role=actor.role.value,
        )
        from app.services.notification_service import NotificationService

        await NotificationService(self.db).notify(
            [item.author_id],
            "article_published",
            {"title": item.title},
            link=f"/articles/{item.slug}",
            entity_type="content",
            entity_id=item.id,
            actor_id=None,
        )
        await self.db.commit()
        await self.db.refresh(item)
        bump_corpus_version()
        if has_adk_credentials():
            import asyncio
            asyncio.create_task(run_index_published_article_task(item.id))
        return to_content_out(item)

    async def unpublish_content(self, content_id: str, actor: User) -> ContentOut:
        item = await self.repo.get_by_id(content_id)
        if not item:
            raise NotFoundError("Content", content_id)
        if actor.role == UserRole.USER and item.author_id != actor.id:
            raise NotFoundError("Content", content_id)

        check_transition_permission(item, "unpublish", actor)

        item.status = ContentStatus.APPROVED
        item.published_at = None
        item.published_by = None
        item.embedding = None
        item.updated_at = datetime.now(timezone.utc)

        from app.ai.cache import bump_corpus_version
        from app.services.knowledge_service import KnowledgeService

        await KnowledgeService(self.db).remove_article_index(item.id)
        bump_corpus_version()

        if actor.role == UserRole.ADMIN and item.author_id != actor.id:
            from app.services.notification_service import NotificationService

            await NotificationService(self.db).notify(
                [item.author_id],
                "article_unpublished",
                {"title": item.title},
                link=f"/content/{item.id}",
                entity_type="content",
                entity_id=item.id,
                actor_id=actor.id,
            )

        await self.activity.log(
            "user",
            actor.id,
            "content.unpublish",
            "content",
            item.id,
            {"title": item.title},
            actor_role=actor.role.value,
        )
        await self.db.commit()
        await self.db.refresh(item)
        return to_content_out(item)

    async def soft_delete_content(self, content_id: str, actor: User) -> None:
        item = await self.repo.get_by_id(content_id)
        if not item:
            raise NotFoundError("Content", content_id)

        assert_owner(item, actor)
        if actor.role != UserRole.ADMIN and item.status == ContentStatus.PUBLISHED:
            raise PermissionDenied("Authors cannot delete published articles; unpublish first")
        if actor.role == UserRole.EDITOR:
            raise PermissionDenied("Editors cannot delete articles")

        item.is_deleted = True
        item.updated_at = datetime.now(timezone.utc)

        if item.cover_image_url:
            await get_cover_storage().delete_variants(item.cover_image_url)
            item.cover_image_url = None

        from app.ai.cache import bump_corpus_version
        from app.services.knowledge_service import KnowledgeService

        await KnowledgeService(self.db).remove_article_index(item.id)
        bump_corpus_version()
        await self.activity.log(
            "user",
            actor.id,
            "content.delete",
            "content",
            item.id,
            {"title": item.title},
            actor_role=actor.role.value,
        )
        await self.db.commit()

    def _assert_cover_permission(self, item: Content, actor: User) -> None:
        if actor.role == UserRole.ADMIN:
            return
        if item.author_id == actor.id and actor.role == UserRole.USER:
            return
        raise PermissionDenied("Only the article's author or an admin can modify its cover image")

    def _reset_approval_if_needed(self, item: Content) -> bool:
        was_approved_or_published = item.status in (
            ContentStatus.APPROVED,
            ContentStatus.PUBLISHED,
        )
        if item.status in (
            ContentStatus.APPROVED,
            ContentStatus.PUBLISHED,
            ContentStatus.REJECTED,
        ):
            item.status = ContentStatus.DRAFT
            item.published_at = None
            item.published_by = None
        item.content_version = (item.content_version or 1) + 1
        item.updated_at = datetime.now(timezone.utc)
        return was_approved_or_published

    async def upload_cover(
        self,
        content_id: str,
        raw: bytes,
        filename: Optional[str],
        content_type: Optional[str],
        actor: User,
    ) -> ContentOut:
        item = await self.repo.get_by_id(content_id)
        if not item:
            raise NotFoundError("Content", content_id)
        self._assert_cover_permission(item, actor)

        processed = validate_and_process_cover(raw, filename, content_type)
        storage = get_cover_storage()

        old_url = item.cover_image_url
        prefix = uuid.uuid4().hex
        urls = await storage.save_variants(prefix, processed.variants)

        if old_url:
            await storage.delete_variants(old_url)

        item.cover_image_url = urls["1600"]
        item.cover_image_width = processed.width
        item.cover_image_height = processed.height
        item.cover_image_blur = processed.blur_data_url
        approval_reset = self._reset_approval_if_needed(item)

        await self.activity.log(
            "user",
            actor.id,
            "cover_uploaded",
            "content",
            item.id,
            {"cover_image_url": item.cover_image_url, "approval_reset": approval_reset},
            actor_role=actor.role.value,
        )
        await self.db.commit()
        await self.db.refresh(item)
        return to_content_out(item)

    async def remove_cover(self, content_id: str, actor: User) -> ContentOut:
        item = await self.repo.get_by_id(content_id)
        if not item:
            raise NotFoundError("Content", content_id)
        self._assert_cover_permission(item, actor)

        if item.cover_image_url:
            await get_cover_storage().delete_variants(item.cover_image_url)

        item.cover_image_url = None
        item.cover_image_alt = None
        item.cover_image_width = None
        item.cover_image_height = None
        item.cover_image_blur = None
        item.cover_image_credit = None
        approval_reset = self._reset_approval_if_needed(item)

        await self.activity.log(
            "user",
            actor.id,
            "cover_removed",
            "content",
            item.id,
            {"approval_reset": approval_reset},
            actor_role=actor.role.value,
        )
        await self.db.commit()
        await self.db.refresh(item)
        return to_content_out(item)
