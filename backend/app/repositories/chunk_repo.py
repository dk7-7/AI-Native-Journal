import math
import re
import sqlite3
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.gemini_client import cosine_similarity
from app.core.config import get_settings
from app.db.models.document import Document, DocumentChunk
from app.db.models.user import User, UserRole

settings = get_settings()

RRF_K = 60
RRF_TOP_N = 30


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    title: str
    page_number: int
    chunk_index: int
    text: str
    score: float
    content_id: Optional[str] = None
    section_id: Optional[str] = None
    heading: Optional[str] = None
    vec_sim: float = 0.0
    kw_rank: Optional[int] = None


def rrf_fuse(
    vec_ranked_ids: Sequence[str],
    kw_ranked_ids: Sequence[str],
    *,
    rrf_k: int = RRF_K,
) -> Dict[str, float]:
    """Reciprocal Rank Fusion over two ranked chunk_id lists: sum 1 / (60 + rank)."""
    scores: Dict[str, float] = {}
    for rank, cid in enumerate(vec_ranked_ids, start=1):
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)
    for rank, cid in enumerate(kw_ranked_ids, start=1):
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)
    return scores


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


_FTS_STOPWORDS = {
    "the", "and", "for", "with", "what", "who", "how", "why", "when", "where",
    "are", "is", "was", "were", "can", "does", "did", "all", "out", "any",
    "this", "that", "from", "into", "about", "your", "you", "they", "their",
    "them", "will", "would", "could", "should", "have", "has", "had", "not",
    "but", "which", "many", "much", "more", "most", "some", "such", "than",
}


def _fts5_bm25_search(
    rows: Sequence[Tuple[DocumentChunk, str, Optional[str]]],
    query_text: str,
    limit: int = RRF_TOP_N,
) -> List[str]:
    """Run SQLite FTS5 BM25 keyword search over the visibility-filtered chunks."""
    tokens = [
        t for t in re.findall(r"[a-zA-Z0-9]{2,}", query_text.lower())
        if t not in _FTS_STOPWORDS
    ]
    if not tokens or not rows:
        return []

    fts_query = " OR ".join(f'"{t}"' for t in tokens[:16])
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE chunks_fts USING fts5(chunk_id UNINDEXED, heading, text)"
        )
        conn.executemany(
            "INSERT INTO chunks_fts(chunk_id, heading, text) VALUES (?, ?, ?)",
            [(ch.id, ch.heading or "", ch.text) for ch, _, _ in rows],
        )
        cur = conn.execute(
            "SELECT chunk_id FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY bm25(chunks_fts) LIMIT ?",
            (fts_query, limit),
        )
        return [r[0] for r in cur.fetchall()]
    except sqlite3.Error:
        return []
    finally:
        conn.close()


class ChunkRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_accessible_document(
        self, document_id: str, user: User
    ) -> Optional[Document]:
        stmt = select(Document).where(Document.id == document_id)
        stmt = _apply_visibility_filter(stmt, user)
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def list_accessible_documents(
        self, user: User, status_filter: Optional[str] = None
    ) -> List[Document]:
        stmt = select(Document).order_by(Document.created_at.desc())
        stmt = _apply_visibility_filter(stmt, user)
        if status_filter:
            stmt = stmt.where(Document.index_status == status_filter)
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def _search_postgres(
        self,
        query_text: str,
        query_vec: List[float],
        user: Optional[User],
        document_ids: Optional[List[str]],
        k: int,
    ) -> List[RetrievedChunk]:
        """Database-native pgvector HNSW + PostgreSQL GIN tsvector RRF search."""
        q_dim = len(query_vec)
        vec_literal = "[" + ",".join(f"{x:.6f}" for x in query_vec) + "]"

        vis_clause = "d.visibility = 'public'"
        params: Dict[str, object] = {
            "qvec": vec_literal,
            "qtext": query_text,
            "qdim": q_dim,
            "top_n": RRF_TOP_N,
        }
        if user is not None:
            if user.role == UserRole.ADMIN:
                vis_clause = "TRUE"
            elif user.role == UserRole.EDITOR:
                vis_clause = "(d.owner_id = :uid OR d.visibility IN ('public', 'staff'))"
                params["uid"] = user.id
            else:
                vis_clause = "(d.owner_id = :uid OR d.visibility = 'public')"
                params["uid"] = user.id

        doc_filter = ""
        if document_ids:
            doc_filter = "AND d.id = ANY(:doc_ids)"
            params["doc_ids"] = document_ids

        vec_sql = text(
            f"""
            SELECT c.id, c.document_id, d.title, d.content_id, c.page_number,
                   c.chunk_index, c.section_id, c.heading, c.text,
                   1 - (c.embedding <=> CAST(:qvec AS vector)) AS vec_sim
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE d.index_status IN ('indexed', 'indexing_embeddings')
              AND c.embedding IS NOT NULL
              AND c.embedding_dim = :qdim
              AND {vis_clause}
              {doc_filter}
            ORDER BY c.embedding <=> CAST(:qvec AS vector)
            LIMIT :top_n
            """
        )
        kw_sql = text(
            f"""
            SELECT c.id, c.document_id, d.title, d.content_id, c.page_number,
                   c.chunk_index, c.section_id, c.heading, c.text,
                   ts_rank_cd(c.search_tsv, plainto_tsquery('english', :qtext)) AS kw_score
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            WHERE d.index_status IN ('indexed', 'indexing_embeddings')
              AND c.search_tsv @@ plainto_tsquery('english', :qtext)
              AND {vis_clause}
              {doc_filter}
            ORDER BY kw_score DESC
            LIMIT :top_n
            """
        )

        vec_rows = (await self.db.execute(vec_sql, params)).mappings().all()
        kw_rows = (await self.db.execute(kw_sql, params)).mappings().all()

        min_vec_sim = 0.42 if q_dim >= 512 else 0.30
        vec_ranked = [r["id"] for r in vec_rows if float(r["vec_sim"] or 0.0) >= min_vec_sim]
        kw_ranked = [r["id"] for r in kw_rows]
        rrf_scores = rrf_fuse(vec_ranked, kw_ranked)
        if not rrf_scores:
            return []

        by_id: Dict[str, dict] = {}
        vec_sim_map: Dict[str, float] = {}
        for r in vec_rows:
            by_id[r["id"]] = dict(r)
            vec_sim_map[r["id"]] = float(r["vec_sim"] or 0.0)
        for r in kw_rows:
            by_id.setdefault(r["id"], dict(r))

        kw_rank_map = {cid: idx for idx, cid in enumerate(kw_ranked, start=1)}
        candidates = [
            RetrievedChunk(
                chunk_id=cid,
                document_id=by_id[cid]["document_id"],
                title=by_id[cid]["title"],
                page_number=by_id[cid]["page_number"],
                chunk_index=by_id[cid]["chunk_index"],
                text=by_id[cid]["text"],
                score=round(score, 6),
                content_id=by_id[cid]["content_id"],
                section_id=by_id[cid]["section_id"],
                heading=by_id[cid]["heading"],
                vec_sim=vec_sim_map.get(cid, 0.0),
                kw_rank=kw_rank_map.get(cid),
            )
            for cid, score in rrf_scores.items()
        ]
        return self._apply_diversity_cap(candidates, k=k, single_scope=bool(document_ids and len(document_ids) == 1))

    def _apply_diversity_cap(
        self,
        scored: List[RetrievedChunk],
        *,
        k: int,
        single_scope: bool,
    ) -> List[RetrievedChunk]:
        scored.sort(key=lambda c: c.score, reverse=True)
        max_per_region = 4 if single_scope else 2
        deduped: List[RetrievedChunk] = []
        region_counts: Dict[Tuple[str, str], int] = {}
        for ch in scored:
            region = ch.section_id or f"p{ch.page_number}"
            key = (ch.document_id, region)
            cnt = region_counts.get(key, 0)
            if cnt >= max_per_region:
                continue
            region_counts[key] = cnt + 1
            deduped.append(ch)
            if len(deduped) >= k:
                break
        return deduped

    async def search_chunks(
        self,
        query_text: str,
        query_vec: List[float],
        user: Optional[User],
        document_ids: Optional[List[str]] = None,
        k: int = 6,
    ) -> List[RetrievedChunk]:
        """Hybrid vector + BM25 search fused with RRF and scoped by RBAC permissions in SQL."""
        bind = self.db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            return await self._search_postgres(query_text, query_vec, user, document_ids, k)

        q_dim = len(query_vec)
        stmt = (
            select(DocumentChunk, Document.title, Document.content_id)
            .join(Document, Document.id == DocumentChunk.document_id)
            .where(Document.index_status.in_(["indexed", "indexing_embeddings"]))
        )
        stmt = _apply_visibility_filter(stmt, user)
        if document_ids:
            stmt = stmt.where(Document.id.in_(document_ids))

        res = await self.db.execute(stmt)
        all_rows = res.all()
        if not all_rows:
            return []

        # Separate chunks with matching vector dim (for vector search) while allowing keyword-only on indexing_embeddings (embedding is None)
        compat_rows = [
            (ch, title, cid)
            for ch, title, cid in all_rows
            if ch.embedding and len(ch.embedding) == q_dim
        ]
        kw_rows = [
            (ch, title, cid)
            for ch, title, cid in all_rows
            if (ch.embedding is None) or (len(ch.embedding) == q_dim)
        ]

        min_vec_sim = 0.42 if q_dim >= 512 else 0.30
        vec_scored: List[Tuple[float, DocumentChunk, str, Optional[str]]] = []
        by_id: Dict[str, Tuple[DocumentChunk, str, Optional[str]]] = {
            ch.id: (ch, title, content_id) for ch, title, content_id in kw_rows
        }
        for ch, title, content_id in compat_rows:
            sim = cosine_similarity(query_vec, ch.embedding or [])
            if sim >= min_vec_sim:
                vec_scored.append((sim, ch, title, content_id))

        vec_scored.sort(key=lambda x: x[0], reverse=True)
        vec_ranked_ids = [ch.id for _, ch, _, _ in vec_scored[:RRF_TOP_N]]
        vec_sim_map = {ch.id: sim for sim, ch, _, _ in vec_scored}

        kw_ranked_ids = _fts5_bm25_search(kw_rows, query_text, limit=RRF_TOP_N)
        kw_rank_map = {cid: idx for idx, cid in enumerate(kw_ranked_ids, start=1)}

        rrf_scores = rrf_fuse(vec_ranked_ids, kw_ranked_ids)
        if not rrf_scores:
            return []

        scored: List[RetrievedChunk] = []
        for cid, rrf_score in rrf_scores.items():
            ch, title, content_id = by_id[cid]
            scored.append(
                RetrievedChunk(
                    chunk_id=ch.id,
                    document_id=ch.document_id,
                    title=title,
                    page_number=ch.page_number,
                    chunk_index=ch.chunk_index,
                    text=ch.text,
                    score=round(rrf_score, 6),
                    content_id=content_id,
                    section_id=ch.section_id,
                    heading=ch.heading,
                    vec_sim=round(vec_sim_map.get(cid, 0.0), 4),
                    kw_rank=kw_rank_map.get(cid),
                )
            )

        return self._apply_diversity_cap(
            scored,
            k=k,
            single_scope=bool(document_ids and len(document_ids) == 1),
        )

    async def expand_parent_context(
        self,
        chunks: List[RetrievedChunk],
        *,
        token_budget: int = 1800,
    ) -> List[RetrievedChunk]:
        """Include neighboring chunks (chunk_index +- 1) for top retrieved chunks within token_budget."""
        if not chunks:
            return []

        used_tokens = sum(max(1, len(c.text) // 4) for c in chunks)
        if used_tokens >= token_budget:
            return chunks

        doc_ids = list({c.document_id for c in chunks})
        res = await self.db.execute(
            select(DocumentChunk)
            .where(DocumentChunk.document_id.in_(doc_ids))
            .order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
        )
        by_doc_idx: Dict[Tuple[str, int], DocumentChunk] = {
            (c.document_id, c.chunk_index): c for c in res.scalars().all()
        }

        expanded: List[RetrievedChunk] = []
        for ch in chunks:
            parts = []
            prev_ch = by_doc_idx.get((ch.document_id, ch.chunk_index - 1))
            if prev_ch and prev_ch.section_id == ch.section_id:
                t = max(1, len(prev_ch.text) // 4)
                if used_tokens + t <= token_budget:
                    parts.append(prev_ch.text)
                    used_tokens += t
            parts.append(ch.text)
            next_ch = by_doc_idx.get((ch.document_id, ch.chunk_index + 1))
            if next_ch and next_ch.section_id == ch.section_id:
                t = max(1, len(next_ch.text) // 4)
                if used_tokens + t <= token_budget:
                    parts.append(next_ch.text)
                    used_tokens += t

            merged_text = "\n".join(parts)
            expanded.append(
                RetrievedChunk(
                    chunk_id=ch.chunk_id,
                    document_id=ch.document_id,
                    title=ch.title,
                    page_number=ch.page_number,
                    chunk_index=ch.chunk_index,
                    text=merged_text,
                    score=ch.score,
                    content_id=ch.content_id,
                    section_id=ch.section_id,
                    heading=ch.heading,
                    vec_sim=ch.vec_sim,
                    kw_rank=ch.kw_rank,
                )
            )
        return expanded
