from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import gemini_client, strip_html
from app.core.errors import NotFoundError, PermissionDenied, ValidationError
from app.db.models.approval import ApprovalStatus
from app.db.models.content import ContentStatus
from app.db.models.user import User, UserRole
from app.repositories.approval_repo import ApprovalRepository
from app.repositories.content_repo import ContentRepository
from app.schemas.approval import ApprovalOut
from app.services.activity_service import ActivityService
from app.services.notification_service import NotificationService


class ApprovalService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.approvals = ApprovalRepository(db)
        self.contents = ContentRepository(db)
        self.activity = ActivityService(db)

    async def list_approvals(self, status: Optional[ApprovalStatus] = None) -> List[ApprovalOut]:
        rows = await self.approvals.list_by_status(status)
        result: List[ApprovalOut] = []
        for a in rows:
            content = await self.contents.get_by_id(a.content_id)
            result.append(
                ApprovalOut(
                    id=a.id,
                    content_id=a.content_id,
                    content_version=a.content_version,
                    requested_by=a.requested_by,
                    status=a.status,
                    reviewer_id=a.reviewer_id,
                    reviewer_notes=a.reviewer_notes,
                    created_at=a.created_at,
                    decided_at=a.decided_at,
                    content_title=content.title if content else None,
                    content_status=content.status.value if content else None,
                )
            )
        return result

    async def approve(self, approval_id: str, reviewer: User, notes: Optional[str] = None) -> ApprovalOut:
        if reviewer.role not in (UserRole.EDITOR, UserRole.ADMIN):
            raise PermissionDenied("Only editors or admin can approve content")

        approval = await self.approvals.get_by_id(approval_id)
        if not approval:
            raise NotFoundError("Approval", approval_id)
        if approval.status != ApprovalStatus.PENDING:
            raise ValidationError(f"Approval is already {approval.status.value}")

        content = await self.contents.get_by_id(approval.content_id)
        if not content:
            raise NotFoundError("Content", approval.content_id)
        if content.author_id == reviewer.id and reviewer.role == UserRole.EDITOR:
            raise PermissionDenied("Editors cannot approve their own articles")
        if content.status != ContentStatus.PENDING_REVIEW:
            raise ValidationError("Content is no longer pending review")
        if approval.content_version != content.content_version:
            raise ValidationError("Approval version does not match current content version")

        now = datetime.now(timezone.utc)
        approval.status = ApprovalStatus.APPROVED
        approval.reviewer_id = reviewer.id
        approval.reviewer_notes = notes
        approval.decided_at = now

        content.status = ContentStatus.APPROVED
        content.updated_at = now
        if not content.ai_summary_bullets:
            content.ai_summary_bullets = await gemini_client.generate_summary_bullets(
                content.title, content.body_html
            )
        if not content.embedding:
            content.embedding = await gemini_client.embed_text(
                f"{content.title} {content.summary or ''} {strip_html(content.body_html)}"
            )

        await self.activity.log(
            "user",
            reviewer.id,
            "approval.approve",
            "content",
            content.id,
            {"approval_id": approval.id, "content_version": approval.content_version, "notes": notes},
            actor_role=reviewer.role.value,
        )
        await NotificationService(self.db).notify(
            [content.author_id],
            "article_approved",
            {"title": content.title},
            link=f"/content/{content.id}",
            entity_type="content",
            entity_id=content.id,
            actor_id=reviewer.id,
        )
        await self.db.commit()
        return ApprovalOut(
            id=approval.id,
            content_id=approval.content_id,
            content_version=approval.content_version,
            requested_by=approval.requested_by,
            status=approval.status,
            reviewer_id=approval.reviewer_id,
            reviewer_notes=approval.reviewer_notes,
            created_at=approval.created_at,
            decided_at=approval.decided_at,
            content_title=content.title,
            content_status=content.status.value,
        )

    async def reject(self, approval_id: str, reviewer: User, reason: str) -> ApprovalOut:
        if reviewer.role not in (UserRole.EDITOR, UserRole.ADMIN):
            raise PermissionDenied("Only editors or admin can reject content")
        if not reason or not reason.strip():
            raise ValidationError("A rejection reason is required")

        approval = await self.approvals.get_by_id(approval_id)
        if not approval:
            raise NotFoundError("Approval", approval_id)
        if approval.status != ApprovalStatus.PENDING:
            raise ValidationError(f"Approval is already {approval.status.value}")

        content = await self.contents.get_by_id(approval.content_id)
        if not content:
            raise NotFoundError("Content", approval.content_id)
        if content.author_id == reviewer.id and reviewer.role == UserRole.EDITOR:
            raise PermissionDenied("Editors cannot reject their own articles")

        now = datetime.now(timezone.utc)
        approval.status = ApprovalStatus.REJECTED
        approval.reviewer_id = reviewer.id
        approval.reviewer_notes = reason.strip()
        approval.decided_at = now

        content.status = ContentStatus.REJECTED
        content.updated_at = now

        await self.activity.log(
            "user",
            reviewer.id,
            "approval.reject",
            "content",
            content.id,
            {"approval_id": approval.id, "reason": reason.strip()},
            actor_role=reviewer.role.value,
        )
        await NotificationService(self.db).notify(
            [content.author_id],
            "article_rejected",
            {"title": content.title, "reason": reason.strip()},
            link=f"/content/{content.id}",
            entity_type="content",
            entity_id=content.id,
            actor_id=reviewer.id,
        )
        await self.db.commit()
        return ApprovalOut(
            id=approval.id,
            content_id=approval.content_id,
            content_version=approval.content_version,
            requested_by=approval.requested_by,
            status=approval.status,
            reviewer_id=approval.reviewer_id,
            reviewer_notes=approval.reviewer_notes,
            created_at=approval.created_at,
            decided_at=approval.decided_at,
            content_title=content.title,
            content_status=content.status.value,
        )
