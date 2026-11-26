import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.auth import limiter as auth_limiter
from app.core.security import hash_password
from app.db.models.content import Content, ContentStatus
from app.db.models.user import User, UserRole


@pytest.fixture(autouse=True)
def _reset_auth_limiter():
    auth_limiter._storage.reset()
    yield


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_dashboard_scoping_by_role_and_tampered_query(
    client: AsyncClient, db_session: AsyncSession
):
    # Create a second author (author B) and a brand-new author (author C with 0 articles)
    author_b = User(
        email="authorb@aicms.dev",
        password_hash=hash_password("AuthorB123!"),
        full_name="Author B",
        role=UserRole.USER,
        is_active=True,
    )
    author_c = User(
        email="authorc@aicms.dev",
        password_hash=hash_password("AuthorC123!"),
        full_name="Author C",
        role=UserRole.USER,
        is_active=True,
    )
    db_session.add_all([author_b, author_c])
    await db_session.commit()

    token_a = await _login(client, "user@aicms.dev", "User12345!")
    token_b = await _login(client, "authorb@aicms.dev", "AuthorB123!")
    token_c = await _login(client, "authorc@aicms.dev", "AuthorC123!")
    editor_token = await _login(client, "editor@aicms.dev", "Editor12345!")
    admin_token = await _login(client, "admin@aicms.dev", "Admin12345!")

    # Author A creates 1 draft + 1 submitted (pending_review)
    r1 = await client.post(
        "/api/v1/content",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"title": "Author A Draft", "body_html": "<p>A draft</p>"},
    )
    assert r1.status_code == 201

    r2 = await client.post(
        "/api/v1/content",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"title": "Author A Pending", "body_html": "<p>A pending</p>"},
    )
    assert r2.status_code == 201
    await client.post(
        f"/api/v1/content/{r2.json()['id']}/submit",
        headers={"Authorization": f"Bearer {token_a}"},
    )

    # Author B creates 1 draft and 1 published article directly in DB
    r3 = await client.post(
        "/api/v1/content",
        headers={"Authorization": f"Bearer {token_b}"},
        json={"title": "Author B Draft", "body_html": "<p>B draft</p>"},
    )
    assert r3.status_code == 201
    db_session.add(
        Content(
            title="Author B Published",
            slug="author-b-published",
            body_html="<p>Published by B</p>",
            status=ContentStatus.PUBLISHED,
            author_id=author_b.id,
        )
    )
    # Soft-deleted article for Author A should be excluded everywhere
    me_a = (await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_a}"})).json()
    db_session.add(
        Content(
            title="Author A Deleted",
            slug="author-a-deleted",
            body_html="<p>Deleted</p>",
            status=ContentStatus.PUBLISHED,
            author_id=me_a["id"],
            is_deleted=True,
        )
    )
    await db_session.commit()

    # 1. Author A sees only A's counts (1 draft, 1 pending_review, 0 published) & tampered query ignored
    dash_a = await client.get(
        f"/api/v1/dashboard/stats?scope=all&author_id={author_b.id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert dash_a.status_code == 200
    da = dash_a.json()
    assert da["scope"] == "own"
    assert da["stats"] == {"drafts": 1, "pending_review": 1, "approved": 0, "published": 0}
    assert da["total_content"] == 2
    assert {item["title"] for item in da["recent"]} == {"Author A Draft", "Author A Pending"}

    # 2. Author C (new user with 0 articles) sees all zeros & empty list
    dash_c = await client.get("/api/v1/dashboard/stats", headers={"Authorization": f"Bearer {token_c}"})
    assert dash_c.status_code == 200
    dc = dash_c.json()
    assert dc["scope"] == "own"
    assert dc["stats"] == {"drafts": 0, "pending_review": 0, "approved": 0, "published": 0}
    assert dc["recent"] == []

    # 3. Editor sees own counts (all 0) + review_queue_count=1 (Author A Pending) + needs_review excluding own
    dash_ed = await client.get("/api/v1/dashboard/stats", headers={"Authorization": f"Bearer {editor_token}"})
    assert dash_ed.status_code == 200
    ded = dash_ed.json()
    assert ded["scope"] == "own"
    assert ded["stats"] == {"drafts": 0, "pending_review": 0, "approved": 0, "published": 0}
    assert ded["review_queue_count"] == 1
    assert [n["title"] for n in ded["needs_review"]] == ["Author A Pending"]

    # 4. Admin sees system-wide counts (2 drafts, 1 pending_review, 0 approved, 1 published) and all authors' names
    dash_adm = await client.get("/api/v1/dashboard/stats", headers={"Authorization": f"Bearer {admin_token}"})
    assert dash_adm.status_code == 200
    dadm = dash_adm.json()
    assert dadm["scope"] == "all"
    assert dadm["stats"] == {"drafts": 2, "pending_review": 1, "approved": 0, "published": 1}
    assert dadm["total_content"] == 4
    assert len(dadm["recent"]) == 4
    assert all(item["author_name"] for item in dadm["recent"])
