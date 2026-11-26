from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.auth import limiter as auth_limiter
from app.api.v1.notifications import limiter as notif_limiter
from app.api.v1.public import limiter as public_limiter
from app.core.errors import ValidationError
from app.core.security import hash_password
from app.db.models.notification import Notification
from app.db.models.user import User, UserRole
from app.services.notification_service import NotificationService, validate_internal_link


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    auth_limiter._storage.reset()
    notif_limiter._storage.reset()
    public_limiter._storage.reset()
    yield


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


async def _create_and_submit(client: AsyncClient, token: str, title: str = "Notif Article") -> str:
    res = await client.post(
        "/api/v1/content",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": title,
            "summary": "Summary for notification tests.",
            "body_html": "<p>Body content for notification tests.</p>",
        },
    )
    assert res.status_code == 201, res.text
    cid = res.json()["id"]
    sub = await client.post(
        f"/api/v1/content/{cid}/submit",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert sub.status_code == 200, sub.text
    return cid


@pytest.mark.asyncio
async def test_submit_notifies_editors_and_admins_not_author(client: AsyncClient):
    author_token = await _login(client, "user@aicms.dev", "User12345!")
    editor_token = await _login(client, "editor@aicms.dev", "Editor12345!")
    admin_token = await _login(client, "admin@aicms.dev", "Admin12345!")

    await _create_and_submit(client, author_token, "Submission Alert")

    ed_list = await client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {editor_token}"})
    ad_list = await client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {admin_token}"})
    au_list = await client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {author_token}"})

    assert any(n["type"] == "article_submitted" and "Submission Alert" in n["body"] for n in ed_list.json()["items"])
    assert any(n["type"] == "article_submitted" and "Submission Alert" in n["body"] for n in ad_list.json()["items"])
    assert not any(n["type"] == "article_submitted" for n in au_list.json()["items"])


@pytest.mark.asyncio
async def test_approve_and_reject_notify_author_with_reason(client: AsyncClient):
    author_token = await _login(client, "user@aicms.dev", "User12345!")
    editor_token = await _login(client, "editor@aicms.dev", "Editor12345!")

    await _create_and_submit(client, author_token, "Approved Piece")
    approvals = (await client.get("/api/v1/approvals?status=pending", headers={"Authorization": f"Bearer {editor_token}"})).json()
    app_res = await client.post(
        f"/api/v1/approvals/{approvals[0]['id']}/approve",
        headers={"Authorization": f"Bearer {editor_token}"},
        json={"reviewer_notes": "Great"},
    )
    assert app_res.status_code == 200

    await _create_and_submit(client, author_token, "Rejected Piece")
    approvals2 = (await client.get("/api/v1/approvals?status=pending", headers={"Authorization": f"Bearer {editor_token}"})).json()
    rej_res = await client.post(
        f"/api/v1/approvals/{approvals2[0]['id']}/reject",
        headers={"Authorization": f"Bearer {editor_token}"},
        json={"reason": "Needs stronger citations"},
    )
    assert rej_res.status_code == 200

    au_notifs = (await client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {author_token}"})).json()["items"]
    assert any(n["type"] == "article_approved" and "Approved Piece" in n["body"] for n in au_notifs)
    assert any(
        n["type"] == "article_rejected" and "Needs stronger citations" in n["body"]
        for n in au_notifs
    )


@pytest.mark.asyncio
async def test_self_and_deactivated_user_notifications_suppressed_and_deduped(
    db_session: AsyncSession,
):
    users = (await db_session.execute(select(User))).scalars().all()
    author = next(u for u in users if u.role == UserRole.USER)
    inactive = User(
        email="inactive@aicms.dev",
        password_hash=hash_password("Inactive123!"),
        full_name="Inactive Editor",
        role=UserRole.EDITOR,
        is_active=False,
    )
    db_session.add(inactive)
    await db_session.commit()

    svc = NotificationService(db_session)
    # Self-notification suppressed (actor_id == recipient) and inactive user excluded
    created = await svc.notify(
        [author.id, inactive.id],
        "article_approved",
        {"title": "Self Test"},
        link="/content/123",
        entity_type="content",
        entity_id="123",
        actor_id=author.id,
    )
    assert created == []

    # Duplicate unread within 10 minutes is de-duplicated
    first = await svc.notify(
        [author.id],
        "article_approved",
        {"title": "Dup Test"},
        link="/content/dup",
        entity_type="content",
        entity_id="dup",
        actor_id="other-actor",
    )
    second = await svc.notify(
        [author.id],
        "article_approved",
        {"title": "Dup Test"},
        link="/content/dup",
        entity_type="content",
        entity_id="dup",
        actor_id="other-actor",
    )
    assert len(first) == 1
    assert len(second) == 0


@pytest.mark.asyncio
async def test_preferences_respected_and_external_links_rejected(
    client: AsyncClient, monkeypatch
):
    author_token = await _login(client, "user@aicms.dev", "User12345!")
    editor_token = await _login(client, "editor@aicms.dev", "Editor12345!")

    # Author disables in_app for publishing and enables email
    pref_res = await client.put(
        "/api/v1/notifications/preferences",
        headers={"Authorization": f"Bearer {author_token}"},
        json={
            "email_digest": "daily",
            "items": [
                {"category": "publishing", "in_app": False, "email": True},
                {"category": "account", "in_app": True, "email": False},
                {"category": "documents", "in_app": True, "email": False},
            ],
        },
    )
    assert pref_res.status_code == 200
    assert pref_res.json()["email_digest"] == "daily"

    sent_emails = []

    class _FakeEmailBackend:
        async def send(self, to_email, subject, body_text, unsubscribe_url=None):
            sent_emails.append((to_email, subject, body_text, unsubscribe_url))
            return True

    monkeypatch.setattr("app.services.notification_service.get_email_backend", lambda: _FakeEmailBackend())

    await _create_and_submit(client, author_token, "Pref Check")
    approvals = (await client.get("/api/v1/approvals?status=pending", headers={"Authorization": f"Bearer {editor_token}"})).json()
    await client.post(
        f"/api/v1/approvals/{approvals[0]['id']}/approve",
        headers={"Authorization": f"Bearer {editor_token}"},
        json={},
    )

    au_notifs = (await client.get("/api/v1/notifications", headers={"Authorization": f"Bearer {author_token}"})).json()["items"]
    assert not any(n["type"] == "article_approved" for n in au_notifs)
    assert len(sent_emails) == 1
    assert sent_emails[0][0] == "user@aicms.dev"
    assert "/settings/notifications" in (sent_emails[0][3] or "")

    # External links rejected
    with pytest.raises(ValidationError):
        validate_internal_link("https://evil.com/phish")
    with pytest.raises(ValidationError):
        validate_internal_link("//evil.com/phish")


@pytest.mark.asyncio
async def test_cross_user_isolation_pagination_unread_readall_and_retention(
    client: AsyncClient, db_session: AsyncSession
):
    author_token = await _login(client, "user@aicms.dev", "User12345!")
    editor_token = await _login(client, "editor@aicms.dev", "Editor12345!")

    # Trigger 3 notifications for editor by submitting 3 distinct articles
    for idx in range(3):
        await _create_and_submit(client, author_token, f"Paginate Article {idx}")

    # Pagination limit=2
    page1 = await client.get("/api/v1/notifications?limit=2", headers={"Authorization": f"Bearer {editor_token}"})
    assert page1.status_code == 200
    d1 = page1.json()
    assert len(d1["items"]) == 2
    assert d1["next_cursor"] is not None
    assert d1["unread_count"] == 3

    page2 = await client.get(
        f"/api/v1/notifications?limit=2&cursor={d1['next_cursor']}",
        headers={"Authorization": f"Bearer {editor_token}"},
    )
    assert len(page2.json()["items"]) == 1
    assert page2.json()["next_cursor"] is None

    target_id = d1["items"][0]["id"]
    # Another user (author) cannot read/mark/delete editor's notification -> 404
    for method, url in [
        ("post", f"/api/v1/notifications/{target_id}/read"),
        ("delete", f"/api/v1/notifications/{target_id}"),
    ]:
        r = await getattr(client, method)(url, headers={"Authorization": f"Bearer {author_token}"})
        assert r.status_code == 404

    # Read-all updates unread-count to 0
    ra = await client.post("/api/v1/notifications/read-all", headers={"Authorization": f"Bearer {editor_token}"})
    assert ra.status_code == 200
    uc = await client.get("/api/v1/notifications/unread-count", headers={"Authorization": f"Bearer {editor_token}"})
    assert uc.json()["unread_count"] == 0

    # Retention cleanup: 65-day old read notification & 185-day old unread deleted
    editor = (await db_session.execute(select(User).where(User.email == "editor@aicms.dev"))).scalar_one()
    now = datetime.now(timezone.utc)
    db_session.add(
        Notification(
            user_id=editor.id,
            type="article_submitted",
            title="Old Read",
            body="Old read body",
            is_read=True,
            created_at=now - timedelta(days=65),
        )
    )
    db_session.add(
        Notification(
            user_id=editor.id,
            type="article_submitted",
            title="Ancient Unread",
            body="Ancient unread body",
            is_read=False,
            created_at=now - timedelta(days=185),
        )
    )
    await db_session.commit()

    deleted = await NotificationService(db_session).cleanup_retention(max_per_user=500)
    assert deleted >= 2
