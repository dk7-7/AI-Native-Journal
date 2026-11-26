import pytest
from httpx import AsyncClient


async def login_token(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_health_and_auth_rbac(client: AsyncClient):
    h = await client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json() == {"status": "ok"}

    # Unauthenticated access rejected
    unauth = await client.get("/api/v1/content")
    assert unauth.status_code == 401

    # Editor cannot create content
    editor_token = await login_token(client, "editor@aicms.dev", "Editor12345!")
    res = await client.post(
        "/api/v1/content",
        headers={"Authorization": f"Bearer {editor_token}"},
        json={"title": "Blocked", "body_html": "<p>Nope</p>"},
    )
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_vertical_slice_ai_draft_submit_approve_publish(client: AsyncClient):
    user_token = await login_token(client, "user@aicms.dev", "User12345!")
    editor_token = await login_token(client, "editor@aicms.dev", "Editor12345!")

    # 1. User generates an AI draft (saved as draft with created_by_agent=True)
    gen_res = await client.post(
        "/api/v1/ai/generate",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"topic": "AI Governance in Content Systems", "save_as_draft": True},
    )
    assert gen_res.status_code == 200, gen_res.text
    gen_data = gen_res.json()
    content_id = gen_data["content_id"]
    assert content_id is not None
    assert gen_data["created_by_agent"] is True

    # 2. User updates draft (HTML is sanitized)
    patch_res = await client.patch(
        f"/api/v1/content/{content_id}",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"body_html": "<p>Updated safe text</p><script>alert(1)</script>"},
    )
    assert patch_res.status_code == 200
    assert "<script>" not in patch_res.json()["body_html"]

    # 3. User submits for approval
    sub_res = await client.post(
        f"/api/v1/content/{content_id}/submit",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["status"] == "pending_review"

    # 4. User cannot approve; Editor cannot publish
    approvals_res = await client.get(
        "/api/v1/approvals?status=pending",
        headers={"Authorization": f"Bearer {editor_token}"},
    )
    assert approvals_res.status_code == 200
    approval_id = approvals_res.json()[0]["id"]

    user_approve = await client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"notes": "Self approve"},
    )
    assert user_approve.status_code == 403

    # 5. Editor approves
    app_res = await client.post(
        f"/api/v1/approvals/{approval_id}/approve",
        headers={"Authorization": f"Bearer {editor_token}"},
        json={"notes": "Looks great!"},
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"
    assert app_res.json()["content_status"] == "approved"

    # Editor cannot publish
    ed_pub = await client.post(
        f"/api/v1/content/{content_id}/publish",
        headers={"Authorization": f"Bearer {editor_token}"},
    )
    assert ed_pub.status_code == 403

    # 6. Author (user) publishes their own approved article
    pub_res = await client.post(
        f"/api/v1/content/{content_id}/publish",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"
