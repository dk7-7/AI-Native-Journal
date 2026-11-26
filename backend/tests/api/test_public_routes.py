import pytest
from httpx import AsyncClient

from app.ai.gemini_client import estimate_read_time, gemini_client, strip_html
from app.db.models import Category, Content, ContentStatus, ContentTag


@pytest.mark.asyncio
async def test_public_endpoints_never_expose_drafts_or_agent_metadata(client: AsyncClient, db_session):
    cat = Category(name="Science", slug="science")
    db_session.add(cat)
    await db_session.flush()

    pub_html = (
        "<h2>Photosynthesis</h2>"
        "<p>Plants get energy from sunlight through photosynthesis inside chloroplasts, "
        "converting water and carbon dioxide into glucose.</p>"
    )
    pub = Content(
        title="How Plants Capture Sunlight",
        subtitle="Photosynthesis explained",
        slug="how-plants-capture-sunlight",
        body_html=pub_html,
        summary="Understanding chlorophyll and glucose production.",
        status=ContentStatus.PUBLISHED,
        category_id=cat.id,
        created_by_agent=True,
        read_time_minutes=estimate_read_time(pub_html),
        ai_summary_bullets=["Plants capture sunlight via chlorophyll.", "Water and CO2 become glucose."],
        embedding=await gemini_client.embed_text(f"How Plants Capture Sunlight {strip_html(pub_html)}"),
    )
    draft = Content(
        title="Secret Unpublished Draft",
        slug="secret-unpublished-draft",
        body_html="<p>Never leak this draft.</p>",
        status=ContentStatus.DRAFT,
        category_id=cat.id,
        created_by_agent=True,
    )
    db_session.add_all([pub, draft])
    await db_session.flush()
    db_session.add(ContentTag(content_id=pub.id, tag="biology"))
    await db_session.commit()

    # 1. Public list never returns drafts or created_by_agent
    res = await client.get("/api/v1/public/articles")
    assert res.status_code == 200
    data = res.json()
    slugs = [a["slug"] for a in data["items"]]
    assert "how-plants-capture-sunlight" in slugs
    assert "secret-unpublished-draft" not in slugs
    assert "created_by_agent" not in data["items"][0]

    # 2. Direct slug lookup for draft returns 404
    draft_res = await client.get("/api/v1/public/articles/secret-unpublished-draft")
    assert draft_res.status_code == 404

    # 3. Semantic search finds photosynthesis from "how do plants get energy"
    search_res = await client.get("/api/v1/public/search", params={"q": "how do plants get energy"})
    assert search_res.status_code == 200
    assert any(a["slug"] == "how-plants-capture-sunlight" for a in search_res.json()["items"])

    # 4. Ask the library returns AI-labeled answer with source article
    ask_res = await client.post(
        "/api/v1/public/ask",
        json={"question": "How do plants get energy from sunlight?"},
    )
    assert ask_res.status_code == 200
    ask_data = ask_res.json()
    assert ask_data["ai_generated"] is True
    assert ask_data["sufficient_context"] is True
    assert any(s["slug"] == "how-plants-capture-sunlight" for s in ask_data["sources"])

    # 5. Scoped article ask
    scoped_res = await client.post(
        "/api/v1/public/articles/how-plants-capture-sunlight/ask",
        json={"question": "What do plants convert water and carbon dioxide into?"},
    )
    assert scoped_res.status_code == 200
    assert scoped_res.json()["sufficient_context"] is True

    # 6. View counter increments
    view_res = await client.post("/api/v1/public/articles/how-plants-capture-sunlight/view")
    assert view_res.status_code == 200
    assert view_res.json()["view_count"] == 1
