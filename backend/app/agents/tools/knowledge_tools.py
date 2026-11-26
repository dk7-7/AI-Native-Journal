from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.user import User
from app.repositories.chunk_repo import ChunkRepository
from app.services.knowledge_service import KnowledgeService


async def search_knowledge(
    db: AsyncSession,
    user: User,
    query: str,
    document_ids: Optional[List[str]] = None,
    k: int = 5,
) -> List[Dict[str, Any]]:
    """Read-only tool: retrieve permission-scoped document chunks with scores, titles, and pages."""
    service = KnowledgeService(db)
    chunks = await service.retrieve(
        question=query, user=user, document_ids=document_ids, k=k
    )
    return [
        {
            "chunk_id": ch.chunk_id,
            "document_id": ch.document_id,
            "title": ch.title,
            "page": ch.page_number,
            "score": ch.score,
            "text": ch.text,
        }
        for ch in chunks
    ]


async def get_document_info(
    db: AsyncSession, user: User, document_id: str
) -> Optional[Dict[str, Any]]:
    """Read-only tool: return metadata for an accessible document."""
    repo = ChunkRepository(db)
    doc = await repo.get_accessible_document(document_id, user)
    if not doc:
        return None
    return {
        "id": doc.id,
        "title": doc.title,
        "filename": doc.filename,
        "page_count": doc.page_count,
        "chunk_count": doc.chunk_count,
        "index_status": doc.index_status,
        "visibility": doc.visibility,
    }


async def answer_with_rag_tool(
    db: AsyncSession,
    user: User,
    question: str,
    document_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Read-only tool: run the unified KnowledgeService RAG pipeline with citations."""
    service = KnowledgeService(db)
    res = await service.answer_with_rag(
        question=question, user=user, document_ids=document_ids
    )
    return res.model_dump()
