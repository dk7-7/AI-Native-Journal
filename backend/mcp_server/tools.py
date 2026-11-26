"""MCP server tools exposing RAG search over published CMS content."""

from typing import Any, Dict, List

from app.db.session import async_session_factory
from app.services.knowledge_service import KnowledgeService


async def search_content(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    """MCP tool: semantic search over published articles (anonymous/public scope)."""
    async with async_session_factory() as db:
        service = KnowledgeService(db)
        chunks = await service.retrieve(question=query, user=None, k=limit)
        return [
            {
                "document_id": ch.document_id,
                "title": ch.title,
                "page": ch.page_number,
                "score": ch.score,
                "snippet": ch.text[:400],
            }
            for ch in chunks
        ]
