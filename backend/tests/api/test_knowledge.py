import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.knowledge_service import KnowledgeService


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_knowledge_upload_index_ask_and_permissions(
    client: AsyncClient, db_session: AsyncSession, monkeypatch
):
    async def _noop_bg(_doc_id: str) -> None:
        return None

    monkeypatch.setattr("app.api.v1.knowledge.run_index_document_task", _noop_bg)

    user_token = await _login(client, "user@aicms.dev", "User12345!")
    editor_token = await _login(client, "editor@aicms.dev", "Editor12345!")

    # 1. Upload private TXT document as user
    doc_bytes = (
        b"Solar photosynthesis converts sunlight into chemical energy inside chloroplasts. "
        b"Chlorophyll pigments absorb blue and red light wavelengths efficiently."
    )
    upload_res = await client.post(
        "/api/v1/knowledge/documents",
        headers={"Authorization": f"Bearer {user_token}"},
        files={"file": ("botany.txt", doc_bytes, "text/plain")},
        data={"title": "Botany Notes", "visibility": "private"},
    )
    assert upload_res.status_code == 201, upload_res.text
    doc_id = upload_res.json()["id"]

    # 2. Index into test db_session
    indexed = await KnowledgeService(db_session).index_document(doc_id)
    assert indexed is not None
    assert indexed.index_status == "indexed"
    assert indexed.chunk_count >= 1

    # 3. Ask a supported question -> returns cited answer
    ask_res = await client.post(
        "/api/v1/knowledge/ask",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"question": "How does photosynthesis convert sunlight into chemical energy?"},
    )
    assert ask_res.status_code == 200, ask_res.text
    ask_data = ask_res.json()
    assert ask_data["sufficient_context"] is True
    assert len(ask_data["sources"]) >= 1
    assert ask_data["sources"][0]["document_id"] == doc_id
    assert ask_data["sources"][0]["page"] == 1
    qa_id = ask_data["qa_id"]

    # 4. Ask an unrelated question -> threshold triggers insufficient_context=False
    refusal_res = await client.post(
        "/api/v1/knowledge/ask",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"question": "zzzzqqqqxxxx unrelated quantum basketball score?"},
    )
    assert refusal_res.status_code == 200
    assert refusal_res.json()["sufficient_context"] is False
    assert refusal_res.json()["sources"] == []

    # 5. Another user/editor cannot see private document
    editor_list = await client.get(
        "/api/v1/knowledge/documents",
        headers={"Authorization": f"Bearer {editor_token}"},
    )
    assert editor_list.status_code == 200
    assert all(d["id"] != doc_id for d in editor_list.json()["items"])

    # 6. Feedback + History
    fb_res = await client.post(
        f"/api/v1/knowledge/history/{qa_id}/feedback",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"feedback": 1},
    )
    assert fb_res.status_code == 200
    assert fb_res.json()["feedback"] == 1

    hist_res = await client.get(
        "/api/v1/knowledge/history",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert hist_res.status_code == 200
    assert len(hist_res.json()) >= 2

    # 7. Delete document
    del_res = await client.delete(
        f"/api/v1/knowledge/documents/{doc_id}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert del_res.status_code == 204


@pytest.mark.asyncio
async def test_knowledge_rejects_bad_upload_and_indexes_published_articles(
    client: AsyncClient, db_session: AsyncSession
):
    user_token = await _login(client, "user@aicms.dev", "User12345!")
    editor_token = await _login(client, "editor@aicms.dev", "Editor12345!")

    # Reject bad extension
    bad_res = await client.post(
        "/api/v1/knowledge/documents",
        headers={"Authorization": f"Bearer {user_token}"},
        files={"file": ("script.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_res.status_code == 400

    # Create -> submit -> approve -> publish an article, verify it is indexed in KnowledgeService
    create_res = await client.post(
        "/api/v1/content",
        headers={"Authorization": f"Bearer {user_token}"},
        json={
            "title": "Geothermal Heating Systems",
            "body_html": "<p>Geothermal heat pumps transfer thermal energy from underground reservoirs.</p>",
            "summary": "Overview of geothermal heat pumps.",
        },
    )
    assert create_res.status_code == 201
    cid = create_res.json()["id"]

    await client.post(
        f"/api/v1/content/{cid}/submit",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    approvals = (
        await client.get(
            "/api/v1/approvals?status=pending",
            headers={"Authorization": f"Bearer {editor_token}"},
        )
    ).json()
    aid = next(a["id"] for a in approvals if a["content_id"] == cid)
    await client.post(
        f"/api/v1/approvals/{aid}/approve",
        headers={"Authorization": f"Bearer {editor_token}"},
        json={"notes": "Approved"},
    )
    pub_res = await client.post(
        f"/api/v1/content/{cid}/publish",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert pub_res.status_code == 200

    # Anonymous / public retrieve should now find the article chunks
    chunks = await KnowledgeService(db_session).retrieve(
        question="How do geothermal heat pumps work?", user=None, k=5
    )
    assert any("Geothermal" in c.title for c in chunks)

    # Unpublish removes article chunks
    unpub_res = await client.post(
        f"/api/v1/content/{cid}/unpublish",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert unpub_res.status_code == 200
    chunks_after = await KnowledgeService(db_session).retrieve(
        question="How do geothermal heat pumps work?", user=None, k=5
    )
    assert all("Geothermal" not in c.title for c in chunks_after)
