import re
from dataclasses import dataclass
from typing import List, Optional

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import cosine_similarity
from app.db.models.document import Document, DocumentChunk
from app.db.models.user import User, UserRole


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    title: str
    page_number: int
    chunk_index: int
    text: str
    score: float


def _apply_visibility_filter(stmt, user: Optional[User]):
    """Enforce document access permissions inside the SQL query."""
    if user is None:
        return stmt.where(Document.visibility == "public")
    if user.role == UserRole.ADMIN:
        return stmt
    if user.role == UserRole.EDITOR:
        return stmt.where(
            or_(
                Document.owner_id == user.id,
                Document.visibility.in_(["public", "staff"]),
            )
        )
    return stmt.where(
        or_(
            Document.owner_id == user.id,
            Document.visibility == "public",
        )
    )


def _keyword_score(query: str, text: str) -> float:
    stop = {"the", "and", "for", "with", "what", "who", "how", "all", "out", "list", "are", "is", "of", "in", "to", "a"}
    q_tokens = [t for t in re.findall(r"[a-z0-9]{2,}", query.lower()) if t not in stop]
    if not q_tokens:
        q_tokens = re.findall(r"[a-z0-9]{2,}", query.lower())
    if not q_tokens:
        return 0.0
    text_lower = text.lower()
    t_tokens = set(re.findall(r"[a-z0-9]{2,}", text_lower))
    if not t_tokens:
        return 0.0
    hits = 0.0
    for qt in q_tokens:
        if qt in t_tokens:
            hits += 1.0
        elif any(tt.startswith(qt[:4]) or qt.startswith(tt[:4]) for tt in t_tokens if len(tt) >= 4 and len(qt) >= 4):
            hits += 0.6
    return min(1.0, hits / max(1, len(q_tokens)))


class ChunkRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_accessible_documents(
        self, user: User, status_filter: Optional[str] = None
    ) -> List[Document]:
        stmt = select(Document).order_by(Document.created_at.desc())
        stmt = _apply_visibility_filter(stmt, user)
        if status_filter:
            stmt = stmt.where(Document.index_status == status_filter)
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def get_accessible_document(
        self, document_id: str, user: Optional[User]
    ) -> Optional[Document]:
        stmt = select(Document).where(Document.id == document_id)
        stmt = _apply_visibility_filter(stmt, user)
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def search_chunks(
        self,
        query_text: str,
        query_vec: List[float],
        user: Optional[User],
        document_ids: Optional[List[str]] = None,
        k: int = 6,
    ) -> List[RetrievedChunk]:
        """Hybrid vector + keyword search scoped strictly by caller permissions in SQL."""
        stmt = (
            select(DocumentChunk, Document.title)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(Document.index_status == "indexed")
        )
        stmt = _apply_visibility_filter(stmt, user)
        if document_ids:
            stmt = stmt.where(Document.id.in_(document_ids))

        res = await self.db.execute(stmt)
        rows = res.all()
        if not rows:
            return []

        scored: List[RetrievedChunk] = []
        for chunk, title in rows:
            vec_sim = cosine_similarity(query_vec, chunk.embedding or [])
            kw_sim = _keyword_score(query_text, chunk.text)
            combined = 0.65 * vec_sim + 0.35 * kw_sim
            scored.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    title=title,
                    page_number=chunk.page_number,
                    chunk_index=chunk.chunk_index,
                    text=chunk.text,
                    score=round(combined, 4),
                )
            )

        scored.sort(key=lambda c: c.score, reverse=True)
        # Keep at most 2 chunks from the same (document_id, page_number) region
        deduped: List[RetrievedChunk] = []
        page_counts: dict[tuple[str, int], int] = {}
        for ch in scored:
            key = (ch.document_id, ch.page_number)
            cnt = page_counts.get(key, 0)
            if cnt >= 2:
                continue
            page_counts[key] = cnt + 1
            deduped.append(ch)
            if len(deduped) >= k:
                break
        return deduped
