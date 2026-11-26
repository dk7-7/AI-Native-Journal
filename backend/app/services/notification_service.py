import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import nh3
from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import NotFoundError, ValidationError
from app.db.models.notification import Notification, NotificationPreference
from app.db.models.user import User, UserRole
from app.schemas.notification import (
    NotificationListResponse,
    NotificationOut,
    NotificationPreferenceItem,
    NotificationPreferencesResponse,
    NotificationPreferencesUpdate,
)
from app.services.email_backend import get_email_backend
from app.services.notification_templates import (
    CATEGORY_META,
    EVENT_TO_CATEGORY,
    NOTIFICATION_CATEGORIES,
    render_notification,
)

logger = logging.getLogger("aicms.notifications")


class NotificationBroker:
    """In-memory pub/sub broker for real-time SSE notification delivery."""

    def __init__(self) -> None:
        self._subscribers: Dict[str, Set[asyncio.Queue]] = defaultdict(set)

    def subscribe(self, user_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=50)
        self._subscribers[user_id].add(q)
        return q

    def unsubscribe(self, user_id: str, q: asyncio.Queue) -> None:
        subs = self._subscribers.get(user_id)
        if not subs:
            return
        subs.discard(q)
        if not subs:
            self._subscribers.pop(user_id, None)

    def publish(self, user_id: str, event: str, data: Dict[str, Any]) -> None:
        for q in list(self._subscribers.get(user_id, ())):
            try:
                q.put_nowait({"event": event, "data": data})
            except asyncio.QueueFull:
                pass


notification_broker = NotificationBroker()


def validate_internal_link(link: Optional[str]) -> Optional[str]:
    if link is None or link == "":
        return None
    cleaned = link.strip()
    if not cleaned.startswith("/") or cleaned.startswith("//") or "://" in cleaned:
        raise ValidationError("Notification link must be an internal relative path starting with '/'")
    return cleaned[:255]


def _encode_cursor(created_at: datetime, notif_id: str) -> str:
    return f"{created_at.isoformat()}|{notif_id}"


def _decode_cursor(cursor: str) -> Tuple[datetime, str]:
    try:
        ts_str, notif_id = cursor.split("|", 1)
        dt = datetime.fromisoformat(ts_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt, notif_id
    except Exception as exc:
        raise ValidationError("Invalid pagination cursor") from exc


class NotificationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def notify_role(
        self,
        roles: Iterable[UserRole],
        event_type: str,
        context: Dict[str, Any],
        *,
        link: Optional[str] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        actor_id: Optional[str] = None,
    ) -> List[Notification]:
        role_list = list(roles)
        if not role_list:
            return []
        res = await self.db.execute(
            select(User.id).where(
                User.role.in_(role_list),
                User.is_active.is_(True),
            )
        )
        user_ids = [row[0] for row in res.all()]
        return await self.notify(
            user_ids,
            event_type,
            context,
            link=link,
            entity_type=entity_type,
            entity_id=entity_id,
            actor_id=actor_id,
        )

    async def notify(
        self,
        user_ids: Iterable[str],
        event_type: str,
        context: Dict[str, Any],
        *,
        link: Optional[str] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        actor_id: Optional[str] = None,
    ) -> List[Notification]:
        unique_ids = [uid for uid in dict.fromkeys(user_ids) if uid and uid != actor_id]
        if not unique_ids:
            return []

        safe_link = validate_internal_link(link)
        raw_title, raw_body = render_notification(event_type, context)
        title = nh3.clean(raw_title, tags=set()).strip()[:200]
        body = nh3.clean(raw_body, tags=set()).strip()[:500]
        category = EVENT_TO_CATEGORY.get(event_type, "account")

        # Filter to active users only
        users_res = await self.db.execute(
            select(User).where(User.id.in_(unique_ids), User.is_active.is_(True))
        )
        active_users = users_res.scalars().all()
        if not active_users:
            return []

        active_ids = [u.id for u in active_users]
        prefs_res = await self.db.execute(
            select(NotificationPreference).where(
                NotificationPreference.user_id.in_(active_ids),
                NotificationPreference.category == category,
            )
        )
        pref_by_user = {p.user_id: p for p in prefs_res.scalars().all()}

        # De-duplicate identical unread notifications within 10 minutes
        dedup_cutoff = datetime.now(timezone.utc) - timedelta(minutes=10)
        dedup_filters = [
            Notification.user_id.in_(active_ids),
            Notification.type == event_type,
            Notification.is_read.is_(False),
            Notification.created_at >= dedup_cutoff,
        ]
        if entity_type is not None:
            dedup_filters.append(Notification.entity_type == entity_type)
        if entity_id is not None:
            dedup_filters.append(Notification.entity_id == entity_id)
        existing_res = await self.db.execute(
            select(Notification.user_id).where(*dedup_filters)
        )
        already_notified = {row[0] for row in existing_res.all()}

        created: List[Notification] = []
        email_targets: List[User] = []
        now = datetime.now(timezone.utc)

        for user in active_users:
            if user.id in already_notified:
                continue
            pref = pref_by_user.get(user.id)
            in_app_enabled = pref.in_app if pref is not None else True
            email_enabled = pref.email if pref is not None else False

            if in_app_enabled:
                notif = Notification(
                    user_id=user.id,
                    type=event_type,
                    title=title,
                    body=body,
                    link=safe_link,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    actor_id=actor_id,
                    is_read=False,
                    created_at=now,
                )
                self.db.add(notif)
                created.append(notif)

            if email_enabled:
                email_targets.append(user)

        if created:
            await self.db.flush()
            for notif in created:
                unread = await self.unread_count(notif.user_id)
                payload = NotificationOut.model_validate(notif).model_dump(mode="json")
                notification_broker.publish(notif.user_id, "notification", payload)
                notification_broker.publish(
                    notif.user_id, "unread_count", {"unread_count": unread}
                )

        if email_targets:
            backend = get_email_backend()
            settings = get_settings()
            unsub = f"{settings.FRONTEND_URL.rstrip('/')}/settings/notifications"
            for u in email_targets:
                await backend.send(u.email, title, body, unsubscribe_url=unsub)

        return created

    async def unread_count(self, user_id: str) -> int:
        res = await self.db.execute(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        )
        return int(res.scalar_one() or 0)

    async def list_notifications(
        self,
        user_id: str,
        *,
        cursor: Optional[str] = None,
        limit: int = 20,
        unread_only: bool = False,
        notif_type: Optional[str] = None,
    ) -> NotificationListResponse:
        safe_limit = max(1, min(limit, 50))
        filters = [Notification.user_id == user_id]
        if unread_only:
            filters.append(Notification.is_read.is_(False))
        if notif_type:
            filters.append(Notification.type == notif_type)
        if cursor:
            c_dt, c_id = _decode_cursor(cursor)
            filters.append(
                or_(
                    Notification.created_at < c_dt,
                    and_(Notification.created_at == c_dt, Notification.id < c_id),
                )
            )

        stmt = (
            select(Notification)
            .where(*filters)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(safe_limit + 1)
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        has_more = len(rows) > safe_limit
        items = rows[:safe_limit]
        next_cursor = (
            _encode_cursor(items[-1].created_at, items[-1].id)
            if has_more and items
            else None
        )
        unread = await self.unread_count(user_id)
        return NotificationListResponse(
            items=[NotificationOut.model_validate(n) for n in items],
            next_cursor=next_cursor,
            unread_count=unread,
        )

    async def _get_owned(self, user_id: str, notification_id: str) -> Notification:
        res = await self.db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )
        notif = res.scalar_one_or_none()
        if not notif:
            raise NotFoundError("Notification", notification_id)
        return notif

    async def mark_read(self, user_id: str, notification_id: str) -> NotificationOut:
        notif = await self._get_owned(user_id, notification_id)
        if not notif.is_read:
            notif.is_read = True
            notif.read_at = datetime.now(timezone.utc)
            await self.db.commit()
            await self.db.refresh(notif)
            unread = await self.unread_count(user_id)
            notification_broker.publish(user_id, "unread_count", {"unread_count": unread})
        return NotificationOut.model_validate(notif)

    async def mark_unread(self, user_id: str, notification_id: str) -> NotificationOut:
        notif = await self._get_owned(user_id, notification_id)
        if notif.is_read:
            notif.is_read = False
            notif.read_at = None
            await self.db.commit()
            await self.db.refresh(notif)
            unread = await self.unread_count(user_id)
            notification_broker.publish(user_id, "unread_count", {"unread_count": unread})
        return NotificationOut.model_validate(notif)

    async def mark_all_read(self, user_id: str) -> int:
        now = datetime.now(timezone.utc)
        res = await self.db.execute(
            update(Notification)
            .where(Notification.user_id == user_id, Notification.is_read.is_(False))
            .values(is_read=True, read_at=now)
        )
        await self.db.commit()
        notification_broker.publish(user_id, "unread_count", {"unread_count": 0})
        return int(res.rowcount or 0)

    async def delete_notification(self, user_id: str, notification_id: str) -> None:
        notif = await self._get_owned(user_id, notification_id)
        await self.db.delete(notif)
        await self.db.commit()
        unread = await self.unread_count(user_id)
        notification_broker.publish(user_id, "unread_count", {"unread_count": unread})

    async def clear_read(self, user_id: str) -> int:
        res = await self.db.execute(
            delete(Notification).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(True),
            )
        )
        await self.db.commit()
        return int(res.rowcount or 0)

    async def get_preferences(
        self, user_id: str, user_role: str
    ) -> NotificationPreferencesResponse:
        res = await self.db.execute(
            select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        )
        rows = {p.category: p for p in res.scalars().all()}
        first = next(iter(rows.values()), None)
        items: List[NotificationPreferenceItem] = []
        for cat in NOTIFICATION_CATEGORIES:
            meta = CATEGORY_META[cat]
            if user_role not in meta["roles"]:
                continue
            pref = rows.get(cat)
            items.append(
                NotificationPreferenceItem(
                    category=cat,
                    label=meta["label"],
                    description=meta["description"],
                    in_app=pref.in_app if pref is not None else True,
                    email=pref.email if pref is not None else False,
                )
            )
        return NotificationPreferencesResponse(
            items=items,
            email_digest=first.email_digest if first else "off",  # type: ignore[arg-type]
            quiet_hours_start=first.quiet_hours_start if first else None,
            quiet_hours_end=first.quiet_hours_end if first else None,
        )

    async def update_preferences(
        self, user_id: str, user_role: str, payload: NotificationPreferencesUpdate
    ) -> NotificationPreferencesResponse:
        res = await self.db.execute(
            select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        )
        existing = {p.category: p for p in res.scalars().all()}

        for item in payload.items:
            pref = existing.get(item.category)
            if pref is None:
                pref = NotificationPreference(
                    user_id=user_id,
                    category=item.category,
                    in_app=item.in_app,
                    email=item.email,
                    email_digest=payload.email_digest,
                    quiet_hours_start=payload.quiet_hours_start,
                    quiet_hours_end=payload.quiet_hours_end,
                )
                self.db.add(pref)
                existing[item.category] = pref
            else:
                pref.in_app = item.in_app
                pref.email = item.email
                pref.email_digest = payload.email_digest
                pref.quiet_hours_start = payload.quiet_hours_start
                pref.quiet_hours_end = payload.quiet_hours_end

        # Propagate global digest & quiet hours across any remaining category rows
        for pref in existing.values():
            pref.email_digest = payload.email_digest
            pref.quiet_hours_start = payload.quiet_hours_start
            pref.quiet_hours_end = payload.quiet_hours_end

        await self.db.commit()
        return await self.get_preferences(user_id, user_role)

    async def cleanup_retention(self, max_per_user: int = 500) -> int:
        now = datetime.now(timezone.utc)
        read_cutoff = now - timedelta(days=60)
        any_cutoff = now - timedelta(days=180)
        total_deleted = 0

        res1 = await self.db.execute(
            delete(Notification).where(
                Notification.is_read.is_(True),
                Notification.created_at < read_cutoff,
            )
        )
        total_deleted += int(res1.rowcount or 0)

        res2 = await self.db.execute(
            delete(Notification).where(Notification.created_at < any_cutoff)
        )
        total_deleted += int(res2.rowcount or 0)

        # Enforce per-user cap (keep newest max_per_user)
        user_counts = await self.db.execute(
            select(Notification.user_id, func.count(Notification.id))
            .group_by(Notification.user_id)
            .having(func.count(Notification.id) > max_per_user)
        )
        for uid, _count in user_counts.all():
            keep_stmt = (
                select(Notification.id)
                .where(Notification.user_id == uid)
                .order_by(Notification.created_at.desc(), Notification.id.desc())
                .limit(max_per_user)
            )
            keep_ids = [r[0] for r in (await self.db.execute(keep_stmt)).all()]
            if keep_ids:
                res3 = await self.db.execute(
                    delete(Notification).where(
                        Notification.user_id == uid,
                        Notification.id.notin_(keep_ids),
                    )
                )
                total_deleted += int(res3.rowcount or 0)

        await self.db.commit()
        return total_deleted
