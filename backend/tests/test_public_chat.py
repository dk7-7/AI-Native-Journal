import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.public import limiter
from app.db.models import Category, Content, ContentStatus
from app.services.public_service import sanitize_chat_answer


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    limiter._storage.reset()
    yield


def test_sanitizer_strips_leaked_structured_fields():
    leaked = (
        "CM Vijay focused on infrastructure modernization.\n"
        "sufficient_context: true\n"
        "`citations`: [1]\n"
        "suggestions: ['Tell me more']\n"
        "<script>alert(1)</script>"
    )
    cleaned = sanitize_chat_answer(leaked)
    assert "sufficient_context" not in cleaned.lower()
    assert "citations" not in cleaned.lower()
    assert "suggestions" not in cleaned.lower()
    assert "<script>" not in cleaned
    assert "CM Vijay focused on infrastructure modernization." in cleaned


@pytest.mark.asyncio
async def test_public_chat_aggregate_intent(client: AsyncClient, db_session: AsyncSession):
    cat = (await db_session.execute(Category.__table__.select().limit(1))).first()
    cat_id = cat.id if cat else None

    a1 = Content(
        title="Vector Search in Practice",
        slug="vector-search-in-practice",
        body_html="<p>Hybrid vector search combines embeddings and keyword matching.</p>",
        summary="A guide to hybrid vector search.",
        status=ContentStatus.PUBLISHED,
        category_id=cat_id,
        view_count=42,
    )
    a2 = Content(
        title="Editorial Governance Guide",
        slug="editorial-governance-guide",
        body_html="<p>Every AI draft requires human editor review before publishing.</p>",
        summary="Human-in-the-loop publishing.",
        status=ContentStatus.PUBLISHED,
        category_id=cat_id,
        view_count=12,
    )
    db_session.add_all([a1, a2])
    await db_session.commit()

    res = await client.post(
        "/api/v1/public/chat",
        json={"message": "What is the most popular article?", "history": []},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["sufficient_context"] is True
    assert "Vector Search in Practice" in data["answer"]
    assert "42" in data["answer"]
    assert len(data["sources"]) >= 1
    assert data["sources"][0]["slug"] == "vector-search-in-practice"


@pytest.mark.asyncio
async def test_public_chat_warm_refusal_on_missing_context(
    client: AsyncClient, db_session: AsyncSession
):
    a1 = Content(
        title="Editorial Governance Guide",
        slug="editorial-governance-guide-refusal",
        body_html="<p>Every AI draft requires human editor review before publishing.</p>",
        summary="Human-in-the-loop publishing.",
        status=ContentStatus.PUBLISHED,
        view_count=5,
    )
    db_session.add(a1)
    await db_session.commit()

    res = await client.post(
        "/api/v1/public/chat",
        json={"message": "What is the quantum chromodynamics coupling constant?", "history": []},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["sufficient_context"] is False
    assert data["sources"] == []
    assert "provided text" not in data["answer"].lower()
    assert "excerpts" not in data["answer"].lower()
    assert len(data["suggestions"]) >= 1
