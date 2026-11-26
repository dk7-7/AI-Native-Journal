import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.security import hash_password
from app.db.models import Content, ContentStatus, User, UserRole
from app.services.user_service import UserService


async def login_token(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_register_ignores_admin_role_and_creates_user(client: AsyncClient):
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "newauthor@aicms.dev",
            "password": "Password123!",
            "full_name": "New Author",
            "role": "admin",
        },
    )
    assert res.status_code == 201, res.text
    assert res.json()["role"] == "user"


@pytest.mark.asyncio
async def test_single_admin_enforced_across_api_service_and_db(client: AsyncClient, db_session):
    admin_token = await login_token(client, "admin@aicms.dev", "Admin12345!")
    user = (
        await db_session.execute(select(User).where(User.email == "user@aicms.dev"))
    ).scalar_one()
    admin = (
        await db_session.execute(select(User).where(User.role == UserRole.ADMIN))
    ).scalar_one()

    # 1. API: cannot promote user to admin
    r1 = await client.patch(
        f"/api/v1/admin/users/{user.id}/role",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"role": "admin"},
    )
    assert r1.status_code == 403

    # 2. API: cannot demote or deactivate admin
    r2 = await client.patch(
        f"/api/v1/admin/users/{admin.id}/role",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"role": "editor"},
    )
    assert r2.status_code == 403

    r3 = await client.patch(
        f"/api/v1/admin/users/{admin.id}/active",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert r3.status_code in (403, 422)

    # 3. Service layer: set_role rejects admin
    svc = UserService(db_session)
    with pytest.raises(Exception):
        await svc.set_role(user.id, UserRole.ADMIN, admin)

    # 4. DB layer: partial unique index rejects second admin row
    db_session.add(
        User(
            email="rogue_admin@aicms.dev",
            password_hash=hash_password("Password123!"),
            full_name="Rogue",
            role=UserRole.ADMIN,
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()


@pytest.mark.asyncio
async def test_approval_version_binding_edit_resets_and_reject_requires_reason(client: AsyncClient):
    user_token = await login_token(client, "user@aicms.dev", "User12345!")
    editor_token = await login_token(client, "editor@aicms.dev", "Editor12345!")

    # Register second author
    await client.post(
        "/api/v1/auth/register",
        json={"email": "other@aicms.dev", "password": "Password123!", "full_name": "Other Author"},
    )
    other_token = await login_token(client, "other@aicms.dev", "Password123!")

    # User creates draft
    c_res = await client.post(
        "/api/v1/content",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"title": "Versioned Article", "body_html": "<p>V1</p>"},
    )
    cid = c_res.json()["id"]

    # User cannot publish unapproved draft
    p_unapproved = await client.post(
        f"/api/v1/content/{cid}/publish",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert p_unapproved.status_code == 403

    # User submits
    await client.post(f"/api/v1/content/{cid}/submit", headers={"Authorization": f"Bearer {user_token}"})

    # Reject without reason -> 422
    approvals = (
        await client.get("/api/v1/approvals?status=pending", headers={"Authorization": f"Bearer {editor_token}"})
    ).json()
    aid = approvals[0]["id"]
    bad_reject = await client.post(
        f"/api/v1/approvals/{aid}/reject",
        headers={"Authorization": f"Bearer {editor_token}"},
        json={},
    )
    assert bad_reject.status_code == 422

    # Editor approves
    await client.post(
        f"/api/v1/approvals/{aid}/approve",
        headers={"Authorization": f"Bearer {editor_token}"},
        json={"notes": "Approved V1"},
    )

    # Other user cannot publish user's approved article (404)
    other_pub = await client.post(
        f"/api/v1/content/{cid}/publish",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert other_pub.status_code == 404

    # Editing an approved article resets status to draft and invalidates old approval
    edit_res = await client.patch(
        f"/api/v1/content/{cid}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"body_html": "<p>V2 swapped content</p>"},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["status"] == "draft"
    assert edit_res.json()["content_version"] == 2

    # Publishing after edit is rejected
    pub_stale = await client.post(
        f"/api/v1/content/{cid}/publish",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert pub_stale.status_code == 403


@pytest.mark.asyncio
async def test_editor_cannot_self_approve_and_deactivated_token_fails_immediately(
    client: AsyncClient, db_session
):
    admin_token = await login_token(client, "admin@aicms.dev", "Admin12345!")
    editor_token = await login_token(client, "editor@aicms.dev", "Editor12345!")

    editor = (
        await db_session.execute(select(User).where(User.email == "editor@aicms.dev"))
    ).scalar_one()

    # Create a pending_review content authored by the editor directly in DB to test no-self-approval
    c = Content(
        title="Editor Authored",
        slug="editor-authored-test",
        body_html="<p>Test</p>",
        status=ContentStatus.PENDING_REVIEW,
        author_id=editor.id,
        content_version=1,
    )
    db_session.add(c)
    await db_session.flush()
    from app.db.models import Approval, ApprovalStatus

    a = Approval(
        content_id=c.id,
        content_version=1,
        requested_by=editor.id,
        status=ApprovalStatus.PENDING,
    )
    db_session.add(a)
    await db_session.commit()

    # Editor cannot approve own article
    self_app = await client.post(
        f"/api/v1/approvals/{a.id}/approve",
        headers={"Authorization": f"Bearer {editor_token}"},
        json={"notes": "Trying self approve"},
    )
    assert self_app.status_code == 403

    # Deactivate editor -> old token immediately returns 403
    deact = await client.patch(
        f"/api/v1/admin/users/{editor.id}/active",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"is_active": False},
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    old_tok_res = await client.get(
        "/api/v1/approvals?status=pending",
        headers={"Authorization": f"Bearer {editor_token}"},
    )
    assert old_tok_res.status_code == 403
