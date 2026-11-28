"""Unified RetrievalService wrapping ChunkRepository for all RAG surfaces."""

import asyncio
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings import embed_query
from app.ai.telemetry import RagTimer
from app.core.errors import NotFoundError
from app.db.models.content import Content, ContentStatus
from app.db.models.document import Document
from app.db.models.user import User
from app.repositories.chunk_repo import ChunkRepository, RetrievedChunk


class RetrievalService:
    """Single retrieval entrypoint for Knowledge Assistant, Public Chat, Library Ask, and Scoped Article Ask."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = ChunkRepository(db)

    async def _ensure_published_articles_indexed(
        self, slug: Optional[str] = None, content_id: Optional[str] = None
    ) -> Optional[List[str]]:
        """Ensure target published article(s) have Document rows in document_chunks."""
        from app.services.knowledge_service import KnowledgeService

        stmt = select(Content).where(
            Content.status == ContentStatus.PUBLISHED,
            Content.is_deleted.is_(False),
        )
        if slug:
            stmt = stmt.where(Content.slug == slug)
        if content_id:
            stmt = stmt.where(Content.id == content_id)

        articles = list((await self.db.execute(stmt)).scalars().all())
        if (slug or content_id) and not articles:
            raise NotFoundError("Article", slug or content_id or "")

        if not articles:
            return []

        article_ids = [a.id for a in articles]
        doc_stmt = select(Document).where(
            Document.source_type == "article",
            Document.content_id.in_(article_ids),
        )
        existing_docs = list((await self.db.execute(doc_stmt)).scalars().all())
        indexed_by_cid: Dict[str, Document] = {
            d.content_id: d
            for d in existing_docs
            if d.content_id and d.index_status == "indexed"
        }

        missing = [a for a in articles if a.id not in indexed_by_cid]
        if missing:
            ks = KnowledgeService(self.db)
            for item in missing:
                doc = await ks.index_published_article(item)
                if doc and item.id:
                    indexed_by_cid[item.id] = doc
            await self.db.commit()

        return [d.id for d in indexed_by_cid.values()]

    async def search_public_articles(
        self,
        query_text: str,
        *,
        slug: Optional[str] = None,
        content_id: Optional[str] = None,
        k: int = 4,
        timer: Optional[RagTimer] = None,
    ) -> List[RetrievedChunk]:
        """Search indexed published articles (anonymous/public visibility) via ChunkRepository."""
        doc_ids_task = self._ensure_published_articles_indexed(
            slug=slug, content_id=content_id
        )
        if timer:
            with timer.stage("query_embedding"):
                q_vec, doc_ids = await asyncio.gather(
                    embed_query(query_text), doc_ids_task
                )
        else:
            q_vec, doc_ids = await asyncio.gather(
                embed_query(query_text), doc_ids_task
            )

        if not doc_ids:
            return []

        if timer:
            with timer.stage("retrieval"):
                return await self.repo.search_chunks(
                    query_text=query_text,
                    query_vec=q_vec,
                    user=None,
                    document_ids=doc_ids,
                    k=k,
                )
        return await self.repo.search_chunks(
            query_text=query_text,
            query_vec=q_vec,
            user=None,
            document_ids=doc_ids,
            k=k,
        )

    async def search_knowledge(
        self,
        query_text: str,
        *,
        user: Optional[User],
        document_ids: Optional[List[str]] = None,
        k: int = 6,
        timer: Optional[RagTimer] = None,
        precomputed_vec: Optional[List[float]] = None,
    ) -> List[RetrievedChunk]:
        """Search RBAC-scoped documents and published articles for Knowledge Assistant."""
        if precomputed_vec is not None:
            q_vec = precomputed_vec
        elif timer:
            with timer.stage("query_embedding"):
                q_vec = await embed_query(query_text)
        else:
            q_vec = await embed_query(query_text)

        if timer:
            with timer.stage("retrieval"):
                return await self.repo.search_chunks(
                    query_text=query_text,
                    query_vec=q_vec,
                    user=user,
                    document_ids=document_ids,
                    k=k,
                )
        return await self.repo.search_chunks(
            query_text=query_text,
            query_vec=q_vec,
            user=user,
            document_ids=document_ids,
            k=k,
        )
