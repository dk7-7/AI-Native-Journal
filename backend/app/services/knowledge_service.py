import asyncio
import hashlib
import json
import logging
import random
import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import AsyncIterator, Dict, List, Optional

from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.adk_agents import (
    generate_structured_with_repair,
    has_adk_credentials,
    run_adk_agent,
    stream_genai_text,
)
from app.ai.chunking import chunk_article_html, chunk_pages
from app.ai.embeddings import (
    TokenBucketLimiter,
    embed_query,
    embed_texts,
    embed_texts_with_stats,
    get_cached_chunk_embedding,
    set_cached_chunk_embedding,
)
from app.ai.extraction import (
    ExtractionError,
    clean_extracted_text,
    extract_pages,
    extract_pages_async,
    validate_upload,
)
from app.ai.gemini_client import gemini_client, strip_html
from app.ai.grounding import (
    build_deterministic_suggestions,
    compute_lexical_overlap,
    validate_used_passages,
)
from app.ai.reranker import rerank_chunks
from app.ai.telemetry import RagTimer, log_rag_timings
from app.ai.thresholds import CALIBRATED_THRESHOLDS, is_prompt_injection
from app.services.retrieval_service import RetrievalService
from app.services.storage_backend import get_knowledge_storage
from app.core.config import get_settings
from app.core.crypto import decrypt_bytes, encrypt_bytes
from app.db.models.content import Content
from app.db.models.document import Document, DocumentChunk, QAHistory
from app.db.models.user import User
from app.db.session import async_session_factory
from app.repositories.chunk_repo import ChunkRepository, RetrievedChunk
from app.schemas.knowledge import (
    AskResponse,
    ChatTurn,
    RagAnswer,
    SourceReference,
)

logger = logging.getLogger("aicms.services.knowledge")
settings = get_settings()

INDEX_TIMEOUT_SECONDS = 180.0
BULK_INSERT_BATCH_SIZE = 150
BATCH_WRITE_TIMEOUT_SECONDS = 30.0
BATCH_WRITE_RETRIES = 3
EMBED_BATCH_SIZE = 100
EMBED_MAX_CONCURRENCY = 5
_INDEX_JOB_SEM = asyncio.Semaphore(2)
_SHARED_EMBED_LIMITER = TokenBucketLimiter(rate_per_sec=8.0, capacity=12)

PROMPT_PATH = Path(__file__).resolve().parent.parent / "ai" / "prompts" / "rag_answer.md"


def _load_rag_prompt() -> str:
    if PROMPT_PATH.exists():
        return PROMPT_PATH.read_text(encoding="utf-8")
    return (
        "Answer ONLY from the numbered context passages. "
        "If unsupported, set sufficient_context=false and leave citations empty."
    )


_REWRITE_PRONOUN_RE = re.compile(
    r"\b(it|its|that|this|they|them|their|he|him|his|she|her|more|else|same|above|previous|former|latter|the author)\b",
    re.IGNORECASE,
)


def needs_query_rewrite(question: str, history: Optional[List[ChatTurn]]) -> bool:
    if not history:
        return False
    words = question.strip().split()
    if len(words) > 6 and not _REWRITE_PRONOUN_RE.search(question):
        return False
    return True


class KnowledgeService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = ChunkRepository(db)
        self.retrieval = RetrievalService(db)

    async def _embed_chunks_incremental(
        self, doc_id: str, chunks_data: List[Dict]
    ) -> List[List[float]]:
        """Reuse existing embeddings when chunk content_hash & dimension match."""
        expected_dim = settings.EMBEDDING_DIM if gemini_client._client is not None else 128
        res = await self.db.execute(
            select(DocumentChunk.content_hash, DocumentChunk.embedding).where(
                DocumentChunk.document_id == doc_id
            )
        )
        existing_map: Dict[str, List[float]] = {
            h: emb
            for h, emb in res.all()
            if h and isinstance(emb, list) and len(emb) == expected_dim
        }

        vectors: List[Optional[List[float]]] = [None] * len(chunks_data)
        to_embed_indices: List[int] = []
        to_embed_texts: List[str] = []

        for idx, c_data in enumerate(chunks_data):
            cached = existing_map.get(c_data["content_hash"])
            if cached is not None:
                vectors[idx] = cached
            else:
                to_embed_indices.append(idx)
                to_embed_texts.append(c_data.get("embedding_text") or c_data["text"])

        if to_embed_texts:
            new_vecs = await embed_texts(to_embed_texts, task="RETRIEVAL_DOCUMENT")
            for idx, vec in zip(to_embed_indices, new_vecs):
                vectors[idx] = vec

        return [v if v is not None else [] for v in vectors]

    async def create_document_from_upload(
        self,
        owner: User,
        filename: str,
        mime_type: str,
        content: bytes,
        title: Optional[str] = None,
        visibility: str = "private",
    ) -> Document:
        ext = validate_upload(filename, mime_type, content)
        if visibility not in {"private", "staff", "public"}:
            visibility = "private"

        doc_id = str(uuid.uuid4())
        object_path = f"{owner.id}/{doc_id}/{uuid.uuid4().hex}.bin"
        encrypted = encrypt_bytes(content)
        stored_path = await get_knowledge_storage().put(
            object_path, encrypted, content_type="application/octet-stream"
        )

        content_hash = hashlib.sha256(content).hexdigest()
        doc_title = (title or Path(filename).stem or "Untitled Document").strip()[:255]

        doc = Document(
            id=doc_id,
            owner_id=owner.id,
            title=doc_title,
            filename=Path(filename).name[:255],
            mime_type=mime_type or "application/octet-stream",
            file_size=len(content),
            file_path=stored_path,
            source_type="upload",
            visibility=visibility,
            index_status="pending",
            embedding_model=settings.EMBEDDING_MODEL,
            content_hash=content_hash,
        )
        self.db.add(doc)
        await self.db.commit()
        await self.db.refresh(doc)
        return doc

    async def _run_batch_with_retry(self, label: str, coro_fn) -> None:
        """Execute a single DB batch write with per-batch timeout and transient-error retries."""
        last_exc: Optional[Exception] = None
        for attempt in range(BATCH_WRITE_RETRIES):
            t0 = time.perf_counter()
            try:
                await asyncio.wait_for(coro_fn(), timeout=BATCH_WRITE_TIMEOUT_SECONDS)
                elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
                logger.info("DB batch %s succeeded in %.1fms", label, elapsed_ms)
                return
            except Exception as exc:
                last_exc = exc
                elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
                logger.warning(
                    "DB batch %s attempt %d/%d failed after %.1fms: %s",
                    label,
                    attempt + 1,
                    BATCH_WRITE_RETRIES,
                    elapsed_ms,
                    exc,
                )
                try:
                    await self.db.rollback()
                except Exception:
                    pass
                if attempt + 1 < BATCH_WRITE_RETRIES:
                    backoff = 0.5 * (2**attempt) + random.uniform(0.0, 0.2)
                    await asyncio.sleep(backoff)
        assert last_exc is not None
        raise last_exc

    def _build_idempotent_chunk_insert(self, batch: List[dict]):
        dialect_name = self.db.bind.dialect.name if self.db.bind is not None else "sqlite"
        if dialect_name == "postgresql":
            from sqlalchemy.dialects.postgresql import insert as pg_insert

            return (
                pg_insert(DocumentChunk)
                .values(batch)
                .on_conflict_do_nothing(index_elements=["document_id", "chunk_index"])
            )
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        return (
            sqlite_insert(DocumentChunk)
            .values(batch)
            .on_conflict_do_nothing(index_elements=["document_id", "chunk_index"])
        )

    async def index_document(self, document_id: str) -> Optional[Document]:
        res = await self.db.execute(select(Document).where(Document.id == document_id))
        doc = res.scalar_one_or_none()
        if not doc:
            return None

        try:
            await asyncio.wait_for(
                self._index_document_inner(doc),
                timeout=INDEX_TIMEOUT_SECONDS,
            )
            return doc
        except asyncio.TimeoutError:
            logger.error("Document indexing timed out for %s after %ss", document_id, INDEX_TIMEOUT_SECONDS)
            await self._mark_index_failed(
                document_id,
                f"Indexing timed out after {int(INDEX_TIMEOUT_SECONDS)}s (interrupted, please reindex).",
            )
            await self.db.refresh(doc)
            return doc
        except asyncio.CancelledError:
            logger.warning("Document indexing cancelled for %s", document_id)
            await self._mark_index_failed(
                document_id,
                "Indexing was interrupted (server reload/shutdown), please reindex.",
            )
            raise
        except Exception as exc:
            logger.exception("Document indexing failed for %s: %s", document_id, exc)
            await self._mark_index_failed(document_id, str(exc)[:500], notify=True)
            await self.db.refresh(doc)
            return doc

    async def _mark_index_failed(
        self, document_id: str, error_msg: str, notify: bool = False
    ) -> None:
        try:
            await self.db.rollback()
        except Exception:
            pass
        try:
            res = await self.db.execute(select(Document).where(Document.id == document_id))
            doc = res.scalar_one_or_none()
            if not doc:
                return
            doc.index_status = "failed"
            doc.index_stage = "failed"
            doc.index_error = error_msg[:500]
            if notify and doc.owner_id:
                from app.services.notification_service import NotificationService

                await NotificationService(self.db).notify(
                    [doc.owner_id],
                    "document_failed",
                    {"filename": doc.filename},
                    link="/knowledge",
                    entity_type="document",
                    entity_id=doc.id,
                    actor_id=None,
                )
            await self.db.commit()
        except Exception as inner_exc:
            logger.exception("Failed to record failed status for %s: %s", document_id, inner_exc)

    async def _index_document_inner(self, doc: Document) -> None:
        import tempfile

        t_total_start = time.perf_counter()
        timings: Dict[str, object] = dict(doc.index_timings or {})
        db_write_ms = 0.0

        # Check if we can resume Stage 2 (chunks already persisted, only embeddings missing)
        existing_rows = (
            await self.db.execute(
                select(
                    DocumentChunk.id,
                    DocumentChunk.content_hash,
                    DocumentChunk.embedding_text,
                    DocumentChunk.text,
                    DocumentChunk.embedding,
                )
                .where(DocumentChunk.document_id == doc.id)
                .order_by(DocumentChunk.chunk_index)
            )
        ).all()
        can_resume = (
            bool(existing_rows)
            and doc.index_status in ("indexing_embeddings", "failed")
            and doc.index_stage in ("embedding", "failed")
            and any(r.embedding is None for r in existing_rows)
        )

        if not can_resume:
            doc.index_status = "indexing"
            doc.index_stage = "downloading"
            doc.index_progress = 5
            doc.chunks_done = 0
            doc.chunks_total = 0
            doc.index_error = None
            await self.db.commit()

            if not doc.file_path:
                raise ExtractionError("Stored document file is missing.")

            ext = Path(doc.filename or "").suffix.lower() or ".txt"

            t0 = time.perf_counter()
            raw_encrypted = await get_knowledge_storage().get(doc.file_path)
            timings["storage_download_ms"] = round((time.perf_counter() - t0) * 1000, 1)

            t0 = time.perf_counter()
            decrypted = await asyncio.to_thread(decrypt_bytes, raw_encrypted)
            timings["decrypt_ms"] = round((time.perf_counter() - t0) * 1000, 1)

            doc.index_stage = "extracting"
            doc.index_progress = 15
            await self.db.commit()

            t0 = time.perf_counter()
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(decrypted)
                tmp_path = Path(tmp.name)
            async def _on_ocr() -> None:
                doc.index_stage = "ocr"
                doc.index_progress = 20
                await self.db.commit()

            try:
                pages = await extract_pages_async(tmp_path, ext, on_ocr_start=_on_ocr)
            finally:
                tmp_path.unlink(missing_ok=True)
            timings["extraction_ms"] = round((time.perf_counter() - t0) * 1000, 1)
            if not pages:
                raise ExtractionError("No readable text could be extracted from this document.")

            doc.index_stage = "chunking"
            doc.index_progress = 30
            await self.db.commit()

            t0 = time.perf_counter()
            chunks_data = await asyncio.to_thread(chunk_pages, pages, doc_title=doc.title)
            timings["chunking_ms"] = round((time.perf_counter() - t0) * 1000, 1)
            if not chunks_data:
                raise ExtractionError("Document produced zero text chunks.")

            # Stage 1 DB Write: bulk insert chunks without embeddings so keyword search works immediately
            doc.index_stage = "saving"
            doc.index_progress = 40
            doc.chunks_total = len(chunks_data)
            doc.chunks_done = 0
            await self.db.commit()

            t0 = time.perf_counter()
            if doc.index_status not in ("indexing", "indexing_embeddings") or doc.index_stage != "saving":
                await self.db.execute(
                    delete(DocumentChunk).where(DocumentChunk.document_id == doc.id)
                )
                await self.db.commit()

            chunk_rows = [
                {
                    "id": str(uuid.uuid4()),
                    "document_id": doc.id,
                    "chunk_index": c_data["chunk_index"],
                    "page_number": c_data["page_number"],
                    "section_id": c_data.get("section_id"),
                    "heading": c_data.get("heading"),
                    "text": c_data["text"],
                    "embedding_text": c_data.get("embedding_text"),
                    "token_count": c_data["token_count"],
                    "content_hash": c_data["content_hash"],
                    "embedding_dim": settings.EMBEDDING_DIM,
                }
                for c_data in chunks_data
            ]
            total_chunks = len(chunk_rows)
            inserted_so_far = 0
            for batch_idx, start in enumerate(range(0, total_chunks, BULK_INSERT_BATCH_SIZE), start=1):
                batch = chunk_rows[start : start + BULK_INSERT_BATCH_SIZE]

                async def _do_insert_batch(b=batch, b_idx=batch_idx, prev=inserted_so_far):
                    stmt = self._build_idempotent_chunk_insert(b)
                    await self.db.execute(stmt)
                    now_done = min(prev + len(b), total_chunks)
                    await self.db.execute(
                        update(Document)
                        .where(Document.id == doc.id)
                        .values(
                            chunks_done=now_done,
                            index_progress=40 + int(25 * now_done / max(total_chunks, 1)),
                        )
                    )
                    await self.db.commit()

                await self._run_batch_with_retry(
                    f"save[{doc.id}] #{batch_idx} ({inserted_so_far}/{total_chunks})",
                    _do_insert_batch,
                )
                inserted_so_far = min(inserted_so_far + len(batch), total_chunks)
                logger.info(
                    "Saved %d/%d chunks for doc %s",
                    inserted_so_far,
                    total_chunks,
                    doc.id,
                )
            db_write_ms += (time.perf_counter() - t0) * 1000

            await self.db.refresh(doc)
            doc.page_count = max(p for p, _ in pages)
            doc.chunk_count = total_chunks
            doc.index_status = "indexing_embeddings"
            doc.index_stage = "embedding"
            doc.index_progress = 65
            await self.db.commit()

            # Re-fetch persisted IDs so resumed/conflict-skipped rows have their canonical DB IDs
            persisted = (
                await self.db.execute(
                    select(
                        DocumentChunk.id,
                        DocumentChunk.content_hash,
                        DocumentChunk.embedding_text,
                        DocumentChunk.text,
                    )
                    .where(DocumentChunk.document_id == doc.id, DocumentChunk.embedding.is_(None))
                    .order_by(DocumentChunk.chunk_index)
                )
            ).all()
            missing_rows = [
                (r.id, r.content_hash, r.embedding_text, r.text)
                for r in persisted
            ]
            already_done = total_chunks - len(missing_rows)
        else:
            doc.index_status = "indexing_embeddings"
            doc.index_stage = "embedding"
            doc.index_error = None
            total_chunks = len(existing_rows)
            already_done = sum(1 for r in existing_rows if r.embedding is not None)
            doc.chunks_total = total_chunks
            doc.chunks_done = already_done
            doc.index_progress = 45 + int(50 * already_done / max(total_chunks, 1))
            await self.db.commit()
            missing_rows = [
                (r.id, r.content_hash, r.embedding_text, r.text)
                for r in existing_rows
                if r.embedding is None
            ]

        # Stage 2: Concurrent batch embedding for missing chunks with cache reuse
        t_embed_start = time.perf_counter()
        resolved: Dict[str, List[float]] = {}
        to_embed_ids: List[str] = []
        to_embed_hashes: List[str] = []
        to_embed_texts: List[str] = []

        for cid, chash, emb_text, txt in missing_rows:
            cached = (
                get_cached_chunk_embedding(chash, settings.EMBEDDING_DIM)
                if chash
                else None
            )
            if cached is not None:
                resolved[cid] = cached
            else:
                to_embed_ids.append(cid)
                to_embed_hashes.append(chash)
                to_embed_texts.append(emb_text or txt)

        if to_embed_texts:
            vectors, emb_stats = await embed_texts_with_stats(
                to_embed_texts,
                task="RETRIEVAL_DOCUMENT",
                batch_size=EMBED_BATCH_SIZE,
                max_concurrency=EMBED_MAX_CONCURRENCY,
                limiter=_SHARED_EMBED_LIMITER,
            )
            for cid, chash, vec in zip(to_embed_ids, to_embed_hashes, vectors):
                resolved[cid] = vec
                if chash and vec:
                    set_cached_chunk_embedding(chash, vec)
            timings["embedding_batches"] = emb_stats.batches
            timings["embedding_retries"] = emb_stats.retries
            timings["embedding_429s"] = emb_stats.rate_limit_429s
        else:
            timings["embedding_batches"] = 0
            timings["embedding_retries"] = 0
            timings["embedding_429s"] = 0

        timings["embedding_ms"] = round((time.perf_counter() - t_embed_start) * 1000, 1)

        # Persist embeddings in bulk batches
        t_db_upd = time.perf_counter()
        update_payloads = [
            {
                "id": cid,
                "embedding": vec,
                "embedding_dim": len(vec) if vec else settings.EMBEDDING_DIM,
            }
            for cid, vec in resolved.items()
        ]
        done_count = already_done
        for batch_idx, start in enumerate(range(0, len(update_payloads), BULK_INSERT_BATCH_SIZE), start=1):
            batch = update_payloads[start : start + BULK_INSERT_BATCH_SIZE]

            async def _do_update_batch(b=batch, prev=done_count):
                await self.db.execute(update(DocumentChunk), b)
                now_done = min(prev + len(b), total_chunks)
                await self.db.execute(
                    update(Document)
                    .where(Document.id == doc.id)
                    .values(
                        chunks_done=now_done,
                        index_progress=min(98, 65 + int(33 * now_done / max(total_chunks, 1))),
                    )
                )
                await self.db.commit()

            await self._run_batch_with_retry(
                f"embed_save[{doc.id}] #{batch_idx} ({done_count}/{total_chunks})",
                _do_update_batch,
            )
            done_count = min(done_count + len(batch), total_chunks)
        await self.db.refresh(doc)
        db_write_ms += (time.perf_counter() - t_db_upd) * 1000
        timings["db_write_ms"] = round(db_write_ms, 1)
        timings["total_ms"] = round((time.perf_counter() - t_total_start) * 1000, 1)
        timings["chunk_count"] = total_chunks

        stage_keys = [
            "storage_download_ms",
            "decrypt_ms",
            "extraction_ms",
            "chunking_ms",
            "embedding_ms",
            "db_write_ms",
        ]
        slowest_stage = max(
            stage_keys,
            key=lambda k: float(timings.get(k, 0.0) or 0.0),
        )
        timings["slowest_stage"] = slowest_stage

        first_vec = next(iter(resolved.values()), None)
        emb_dim = len(first_vec) if first_vec else settings.EMBEDDING_DIM

        doc.embedding_model = settings.EMBEDDING_MODEL
        doc.embedding_dim = emb_dim
        doc.index_status = "indexed"
        doc.index_stage = "done"
        doc.index_progress = 100
        doc.chunks_done = total_chunks
        doc.chunks_total = total_chunks
        doc.index_timings = timings
        doc.index_error = None

        if doc.owner_id:
            from app.services.notification_service import NotificationService

            await NotificationService(self.db).notify(
                [doc.owner_id],
                "document_indexed",
                {"filename": doc.filename},
                link="/knowledge",
                entity_type="document",
                entity_id=doc.id,
                actor_id=None,
            )
        await self.db.commit()
        await self.db.refresh(doc)
        logger.info(
            "Indexed document %s (%d chunks, slowest=%s): %s",
            doc.id,
            total_chunks,
            slowest_stage,
            timings,
        )

    async def delete_document(self, doc: Document) -> None:
        stored_path = doc.file_path
        await self.db.delete(doc)
        await self.db.commit()
        if stored_path:
            try:
                await get_knowledge_storage().delete(stored_path)
            except Exception as exc:
                logger.warning("Failed to delete storage object %s: %s", stored_path, exc)

    async def index_published_article(self, item: Content) -> Optional[Document]:
        """Chunk and embed a published article into documents/document_chunks."""
        plain = clean_extracted_text(
            f"{item.title}\n\n{item.summary or ''}\n\n{strip_html(item.body_html)}"
        )
        if not plain:
            return None

        res = await self.db.execute(
            select(Document).where(
                Document.content_id == item.id,
                Document.source_type == "article",
            )
        )
        doc = res.scalar_one_or_none()
        if not doc:
            owner_id = item.author_id
            if not owner_id:
                owner_id = (await self.db.execute(select(User.id).limit(1))).scalar_one_or_none() or ""
            doc = Document(
                owner_id=owner_id,
                content_id=item.id,
                title=item.title[:255],
                filename=f"{item.slug}.html"[:255],
                mime_type="text/html",
                file_size=len(plain.encode("utf-8")),
                file_path="",
                source_type="article",
                visibility="public",
                index_status="indexing",
                embedding_model=settings.EMBEDDING_MODEL,
            )
            self.db.add(doc)
            await self.db.flush()
        else:
            doc.title = item.title[:255]
            doc.visibility = "public"
            doc.index_status = "indexing"

        chunks_data = chunk_article_html(
            title=item.title,
            body_html=item.body_html,
            summary=item.summary or "",
        )
        if not chunks_data:
            chunks_data = chunk_pages([(1, plain)], doc_title=item.title)
        vectors = await self._embed_chunks_incremental(doc.id, chunks_data)
        emb_dim = len(vectors[0]) if vectors and vectors[0] else settings.EMBEDDING_DIM
        await self.db.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == doc.id)
        )
        for c_data, vec in zip(chunks_data, vectors):
            self.db.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=c_data["chunk_index"],
                    page_number=c_data["page_number"],
                    section_id=c_data.get("section_id"),
                    heading=c_data.get("heading"),
                    text=c_data["text"],
                    embedding_text=c_data.get("embedding_text"),
                    token_count=c_data["token_count"],
                    content_hash=c_data["content_hash"],
                    embedding=vec,
                    embedding_dim=len(vec) if vec else emb_dim,
                )
            )
        doc.page_count = 1
        doc.chunk_count = len(chunks_data)
        doc.embedding_model = settings.EMBEDDING_MODEL
        doc.embedding_dim = emb_dim
        doc.index_status = "indexed"
        doc.index_error = None
        await self.db.flush()
        return doc

    async def remove_article_index(self, content_id: str) -> None:
        """Remove indexed chunks for an unpublished or deleted article."""
        res = await self.db.execute(
            select(Document).where(
                Document.content_id == content_id,
                Document.source_type == "article",
            )
        )
        for doc in res.scalars().all():
            await self.db.delete(doc)
        await self.db.flush()

    async def _rewrite_query(
        self, question: str, history: Optional[List[ChatTurn]]
    ) -> str:
        if not needs_query_rewrite(question, history) or not has_adk_credentials():
            return question
        recent = history[-4:]
        hist_str = "\n".join(
            f"{t.role}: {re.sub(r'<[^>]+>', '', t.content or '')[:300]}" for t in recent
        )
        try:
            rewritten, _ = await run_adk_agent(
                name="knowledge_query_rewriter_agent",
                instruction=(
                    "Rewrite the follow-up question into a standalone search query "
                    "using the conversation history. Return only the rewritten query."
                ),
                prompt=f"History:\n{hist_str}\n\nFollow-up: {question}",
                temperature=0.0,
                max_output_tokens=100,
                timeout=5.5,
                feature="rewrite",
                db=self.db,
            )
            return rewritten or question
        except Exception:
            return question

    async def retrieve(
        self,
        question: str,
        user: Optional[User],
        document_ids: Optional[List[str]] = None,
        k: int = 6,
        timer: Optional[RagTimer] = None,
        precomputed_vec: Optional[List[float]] = None,
    ) -> List[RetrievedChunk]:
        return await self.retrieval.search_knowledge(
            query_text=question,
            user=user,
            document_ids=document_ids,
            k=k,
            timer=timer,
            precomputed_vec=precomputed_vec,
        )

    async def _rewrite_and_retrieve(
        self,
        question: str,
        user: Optional[User],
        document_ids: Optional[List[str]],
        history: Optional[List[ChatTurn]],
        k: int,
        timer: RagTimer,
    ) -> tuple[str, List[RetrievedChunk]]:
        if needs_query_rewrite(question, history) and has_adk_credentials():
            with timer.stage("query_rewrite"):
                rewritten, orig_vec = await asyncio.gather(
                    self._rewrite_query(question, history),
                    embed_query(question),
                )
            pre_vec = orig_vec if rewritten == question else None
            chunks = await self.retrieve(
                question=rewritten,
                user=user,
                document_ids=document_ids,
                k=k,
                timer=timer,
                precomputed_vec=pre_vec,
            )
            return rewritten, chunks

        chunks = await self.retrieve(
            question=question,
            user=user,
            document_ids=document_ids,
            k=k,
            timer=timer,
        )
        return question, chunks

    async def answer_with_rag(
        self,
        question: str,
        user: Optional[User],
        document_ids: Optional[List[str]] = None,
        history: Optional[List[ChatTurn]] = None,
        k: int = 6,
    ) -> AskResponse:
        trace_id = uuid.uuid4().hex[:16]
        timer = RagTimer(trace_id=trace_id, surface="knowledge")
        if is_prompt_injection(question):
            refusal = (
                "I don't have enough information in the available documents to answer "
                "that question reliably."
            )
            timings = log_rag_timings(timer, extra={"sufficient_context": False, "blocked_injection": True})
            qa = QAHistory(
                user_id=user.id if user else None,
                question=question,
                answer=refusal,
                sufficient_context=False,
                citations=[],
                retrieved_chunk_ids=[],
                scores=[],
                trace_id=trace_id,
                timings=timings,
            )
            self.db.add(qa)
            await self.db.commit()
            await self.db.refresh(qa)
            return AskResponse(
                qa_id=qa.id,
                answer=refusal,
                sufficient_context=False,
                sources=[],
                trace_id=trace_id,
            )

        fetch_k = max(k, 20) if settings.ENABLE_RERANK else k
        search_query, raw_chunks = await self._rewrite_and_retrieve(
            question, user, document_ids, history, fetch_k, timer
        )
        with timer.stage("rerank"):
            chunks = await rerank_chunks(search_query, raw_chunks, top_k=k)

        online = gemini_client._client is not None
        top_score = chunks[0].score if chunks else 0.0
        confidence = CALIBRATED_THRESHOLDS.classify(top_score, "knowledge", online=online) if chunks else "low"

        if not chunks or confidence == "low":
            refusal = (
                "I don't have enough information in the available documents to answer "
                "that question reliably."
            )
            timings = log_rag_timings(timer, extra={"sufficient_context": False, "chunk_count": len(chunks), "confidence": "low"})
            qa = QAHistory(
                user_id=user.id if user else None,
                question=question,
                answer=refusal,
                sufficient_context=False,
                citations=[],
                retrieved_chunk_ids=[c.chunk_id for c in chunks],
                scores=[c.score for c in chunks],
                trace_id=trace_id,
                timings=timings,
            )
            self.db.add(qa)
            await self.db.commit()
            await self.db.refresh(qa)
            return AskResponse(
                qa_id=qa.id,
                answer=refusal,
                sufficient_context=False,
                sources=[],
                trace_id=trace_id,
            )

        prompt_chunks = await self.repo.expand_parent_context(chunks[:5], token_budget=1800)
        context_blocks = []
        total_chars = 0
        for idx, ch in enumerate(prompt_chunks[:5], start=1):
            loc = ch.heading or f"p.{ch.page_number}"
            clean_txt = re.sub(r"<[^>]+>", " ", ch.text or "")
            clean_txt = re.sub(r"\s+", " ", clean_txt).strip()
            block = f"[{idx}] (Doc: \"{ch.title}\", {loc})\n{clean_txt}"
            if total_chars + len(block) > 8000 and context_blocks:
                break
            context_blocks.append(block)
            total_chars += len(block)
        context_str = "\n\n".join(context_blocks)

        rag_answer: Optional[RagAnswer] = None
        used_model: Optional[str] = None
        error_code: Optional[str] = None
        if has_adk_credentials():
            system_prompt = _load_rag_prompt()
            with timer.stage("llm_total"):
                rag_answer, used_model, error_code = await generate_structured_with_repair(
                    name="knowledge_rag_agent",
                    instruction=system_prompt,
                    prompt=(
                        f"Numbered Context Passages:\n{context_str}\n\n"
                        f"Question: {question}"
                    ),
                    output_schema=RagAnswer,
                    temperature=0.1,
                    max_output_tokens=700,
                    timeout=15.0,
                    feature="rag_answer",
                    db=self.db,
                    user=user,
                    trace_id=trace_id,
                )
            timer.set_stage_ms("llm_ttft", timer.stages["llm_total"])

        if rag_answer is None:
            with timer.stage("llm_total"):
                # Smart extractive fallback: score lines across retrieved chunks against question keywords
                stop = {"the", "and", "for", "with", "what", "who", "how", "all", "out", "list", "are", "is", "of", "in", "to", "a", "mentioned"}
                q_words = [
                    w for w in re.findall(r"[a-z0-9]{2,}", question.lower()) if w not in stop
                ]
                best_chunk_idx = 0
                best_lines: List[str] = []
                best_line_score = -1.0

                for idx, ch in enumerate(chunks):
                    lines = [ln.strip() for ln in re.split(r"[\n]+", ch.text) if len(ln.strip()) > 2]
                    for l_idx, ln in enumerate(lines):
                        ln_lower = ln.lower()
                        score = sum(1.0 for w in q_words if w in ln_lower)
                        if ln.isupper() and score > 0:
                            score += 1.5  # strong boost for matching section heading like SKILLS
                        if score > best_line_score:
                            best_line_score = score
                            best_chunk_idx = idx
                            best_lines = lines[l_idx : l_idx + 8]

                top = chunks[best_chunk_idx]
                excerpt = "\n".join(best_lines) if best_lines else top.text[:400]
                rag_answer = RagAnswer(
                    sufficient_context=True,
                    used_passages=[best_chunk_idx + 1],
                    answer=f"Based on \"{top.title}\" (p.{top.page_number}):\n{excerpt} [{best_chunk_idx + 1}]",
                )
            timer.set_stage_ms("llm_ttft", timer.stages["llm_total"])

        # Server-side passage validation + lexical overlap check
        with timer.stage("post_processing"):
            valid_passages, is_sufficient = validate_used_passages(
                rag_answer.used_passages, len(chunks), rag_answer.sufficient_context
            )
            rag_answer.sufficient_context = is_sufficient
            valid_sources: List[SourceReference] = []
            if is_sufficient:
                for num in valid_passages:
                    ch = chunks[num - 1]
                    src_type = "article" if ch.content_id else "document"
                    excerpt = ch.text[:260].strip()
                    valid_sources.append(
                        SourceReference(
                            type=src_type,
                            id=ch.document_id,
                            title=ch.title,
                            slug="",
                            page=ch.page_number,
                            section=ch.heading,
                            excerpt=excerpt,
                            chunk_number=num,
                            chunk_id=ch.chunk_id,
                            document_id=ch.document_id,
                            snippet=excerpt,
                            score=ch.score,
                        )
                    )
                compute_lexical_overlap(
                    rag_answer.answer, [s.excerpt for s in valid_sources]
                )
                if confidence == "medium":
                    rag_answer.answer = (
                        f"This may only partly answer your question. {rag_answer.answer}"
                    )
            else:
                rag_answer.answer = (
                    "I don't have enough information in the available documents to answer "
                    "that question reliably."
                )

            suggestions = build_deterministic_suggestions(
                intent="article_qa",
                asked_questions=[question, *(t.content for t in (history or []) if t.role == "user")],
                titles=[s.title for s in valid_sources],
            )

        timings = log_rag_timings(
            timer,
            model=used_model or "extractive_fallback",
            extra={
                "sufficient_context": rag_answer.sufficient_context,
                "chunk_count": len(chunks),
                "confidence": confidence,
                "error_code": error_code,
            },
        )

        qa = QAHistory(
            user_id=user.id if user else None,
            question=question,
            answer=rag_answer.answer,
            sufficient_context=rag_answer.sufficient_context,
            citations=[s.model_dump() for s in valid_sources],
            retrieved_chunk_ids=[c.chunk_id for c in chunks],
            scores=[c.score for c in chunks],
            trace_id=trace_id,
            timings=timings,
        )
        self.db.add(qa)
        await self.db.commit()
        await self.db.refresh(qa)

        return AskResponse(
            intent="article_qa",
            qa_id=qa.id,
            answer=rag_answer.answer,
            sufficient_context=rag_answer.sufficient_context,
            confidence=confidence if rag_answer.sufficient_context else "low",
            sources=valid_sources,
            suggestions=suggestions,
            trace_id=trace_id,
            error_code=error_code,
        )

    async def stream_answer_with_rag(
        self,
        question: str,
        user: Optional[User],
        document_ids: Optional[List[str]] = None,
        history: Optional[List[ChatTurn]] = None,
        k: int = 6,
    ) -> AsyncIterator[dict]:
        """Stream answer tokens with inline [n] markers followed by a final meta event."""
        res = await self.answer_with_rag(
            question=question,
            user=user,
            document_ids=document_ids,
            history=history,
            k=k,
        )
        words = res.answer.split(" ")
        for idx in range(0, len(words), 3):
            chunk = " ".join(words[idx : idx + 3])
            if idx + 3 < len(words):
                chunk += " "
            yield {"type": "token", "text": chunk}
        yield {
            "type": "meta",
            "qa_id": res.qa_id,
            "sufficient_context": res.sufficient_context,
            "sources": [s.model_dump() for s in res.sources],
            "trace_id": res.trace_id,
        }


async def sweep_stale_indexing_jobs(
    db: AsyncSession, max_age_minutes: int = 10
) -> int:
    """Mark documents stuck in indexing states longer than max_age_minutes as failed."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=max_age_minutes)
    res = await db.execute(
        select(Document).where(
            Document.index_status.in_(["indexing", "indexing_embeddings"]),
            Document.updated_at < cutoff,
        )
    )
    stale_docs = res.scalars().all()
    if not stale_docs:
        return 0
    for doc in stale_docs:
        doc.index_status = "failed"
        doc.index_stage = "failed"
        doc.index_error = (
            f"Indexing interrupted (stale >{max_age_minutes} minutes), please reindex."
        )
    await db.commit()
    logger.warning("Swept %d stale indexing document(s)", len(stale_docs))
    return len(stale_docs)


async def run_index_document_task(document_id: str) -> None:
    """Background task entrypoint using its own DB session, bounded to 2 concurrent jobs."""
    async with _INDEX_JOB_SEM:
        async with async_session_factory() as session:
            service = KnowledgeService(session)
            await service.index_document(document_id)


async def run_index_published_article_task(content_id: str) -> None:
    """Background task to index a published article into document_chunks."""
    from app.ai.cache import bump_corpus_version

    async with async_session_factory() as session:
        item = (
            await session.execute(select(Content).where(Content.id == content_id))
        ).scalar_one_or_none()
        if item:
            await KnowledgeService(session).index_published_article(item)
            await session.commit()
            bump_corpus_version()
