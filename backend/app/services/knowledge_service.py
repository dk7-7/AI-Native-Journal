import hashlib
import json
import logging
import re
import uuid
from pathlib import Path
from typing import List, Optional

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.adk_agents import has_adk_credentials, run_adk_agent
from app.ai.chunking import chunk_pages
from app.ai.embeddings import embed_query, embed_texts
from app.ai.extraction import ExtractionError, clean_extracted_text, extract_pages, validate_upload
from app.ai.gemini_client import gemini_client, strip_html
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

PROMPT_PATH = Path(__file__).resolve().parent.parent / "ai" / "prompts" / "rag_answer.md"


def _load_rag_prompt() -> str:
    if PROMPT_PATH.exists():
        return PROMPT_PATH.read_text(encoding="utf-8")
    return (
        "Answer ONLY from the numbered context passages. "
        "If unsupported, set sufficient_context=false and leave citations empty."
    )


class KnowledgeService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = ChunkRepository(db)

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

        stored_name = f"{uuid.uuid4().hex}{ext}"
        dest = settings.upload_path / stored_name
        dest.write_bytes(encrypt_bytes(content))

        content_hash = hashlib.sha256(content).hexdigest()
        doc_title = (title or Path(filename).stem or "Untitled Document").strip()[:255]

        doc = Document(
            owner_id=owner.id,
            title=doc_title,
            filename=Path(filename).name[:255],
            mime_type=mime_type or "application/octet-stream",
            file_size=len(content),
            file_path=str(dest),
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

    async def index_document(self, document_id: str) -> Optional[Document]:
        res = await self.db.execute(select(Document).where(Document.id == document_id))
        doc = res.scalar_one_or_none()
        if not doc:
            return None

        doc.index_status = "indexing"
        doc.index_error = None
        await self.db.commit()

        try:
            file_path = Path(doc.file_path)
            if not file_path.exists():
                raise ExtractionError("Stored document file is missing.")

            ext = file_path.suffix.lower()
            import tempfile

            decrypted = decrypt_bytes(file_path.read_bytes())
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(decrypted)
                tmp_path = Path(tmp.name)
            try:
                pages = extract_pages(tmp_path, ext)
            finally:
                tmp_path.unlink(missing_ok=True)
            if not pages:
                raise ExtractionError("No readable text could be extracted from this document.")

            chunks_data = chunk_pages(pages)
            if not chunks_data:
                raise ExtractionError("Document produced zero text chunks.")

            texts = [c["text"] for c in chunks_data]
            vectors = await embed_texts(texts, task="RETRIEVAL_DOCUMENT")

            await self.db.execute(
                delete(DocumentChunk).where(DocumentChunk.document_id == doc.id)
            )
            for c_data, vec in zip(chunks_data, vectors):
                self.db.add(
                    DocumentChunk(
                        document_id=doc.id,
                        chunk_index=c_data["chunk_index"],
                        page_number=c_data["page_number"],
                        text=c_data["text"],
                        token_count=c_data["token_count"],
                        content_hash=c_data["content_hash"],
                        embedding=vec,
                    )
                )

            doc.page_count = max(p for p, _ in pages)
            doc.chunk_count = len(chunks_data)
            doc.embedding_model = settings.EMBEDDING_MODEL
            doc.index_status = "indexed"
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
            return doc
        except Exception as exc:
            logger.exception("Document indexing failed for %s: %s", document_id, exc)
            doc.index_status = "failed"
            doc.index_error = str(exc)[:500]
            if doc.owner_id:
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
            await self.db.refresh(doc)
            return doc

    async def delete_document(self, doc: Document) -> None:
        file_path = Path(doc.file_path)
        await self.db.delete(doc)
        await self.db.commit()
        if file_path.exists():
            try:
                file_path.unlink()
            except OSError:
                pass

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
            doc = Document(
                owner_id=item.author_id,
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

        chunks_data = chunk_pages([(1, plain)])
        vectors = await embed_texts(
            [c["text"] for c in chunks_data], task="RETRIEVAL_DOCUMENT"
        )
        await self.db.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == doc.id)
        )
        for c_data, vec in zip(chunks_data, vectors):
            self.db.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=c_data["chunk_index"],
                    page_number=c_data["page_number"],
                    text=c_data["text"],
                    token_count=c_data["token_count"],
                    content_hash=c_data["content_hash"],
                    embedding=vec,
                )
            )
        doc.page_count = 1
        doc.chunk_count = len(chunks_data)
        doc.embedding_model = settings.EMBEDDING_MODEL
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
        if not history or not has_adk_credentials():
            return question
        recent = history[-4:]
        hist_str = "\n".join(f"{t.role}: {t.content}" for t in recent)
        try:
            rewritten, _ = await run_adk_agent(
                name="knowledge_query_rewriter_agent",
                instruction=(
                    "Rewrite the follow-up question into a standalone search query "
                    "using the conversation history. Return only the rewritten query."
                ),
                prompt=f"History:\n{hist_str}\n\nFollow-up: {question}",
                temperature=0.0,
                max_output_tokens=120,
                timeout=8.0,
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
    ) -> List[RetrievedChunk]:
        q_vec = await embed_query(question)
        return await self.repo.search_chunks(
            query_text=question,
            query_vec=q_vec,
            user=user,
            document_ids=document_ids,
            k=k,
        )

    async def answer_with_rag(
        self,
        question: str,
        user: Optional[User],
        document_ids: Optional[List[str]] = None,
        history: Optional[List[ChatTurn]] = None,
        k: int = 6,
    ) -> AskResponse:
        trace_id = uuid.uuid4().hex[:16]
        search_query = await self._rewrite_query(question, history)
        chunks = await self.retrieve(
            question=search_query, user=user, document_ids=document_ids, k=k
        )

        threshold = 0.42 if gemini_client._client is not None else 0.14
        top_score = chunks[0].score if chunks else 0.0

        if not chunks or top_score < threshold:
            refusal = (
                "I don't have enough information in the available documents to answer "
                "that question reliably."
            )
            qa = QAHistory(
                user_id=user.id if user else None,
                question=question,
                answer=refusal,
                sufficient_context=False,
                citations=[],
                retrieved_chunk_ids=[c.chunk_id for c in chunks],
                scores=[c.score for c in chunks],
                trace_id=trace_id,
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

        context_blocks = []
        for idx, ch in enumerate(chunks, start=1):
            context_blocks.append(
                f"[{idx}] (Doc: \"{ch.title}\", p.{ch.page_number})\n{ch.text}"
            )
        context_str = "\n\n".join(context_blocks)

        rag_answer: Optional[RagAnswer] = None
        if has_adk_credentials():
            system_prompt = _load_rag_prompt()
            try:
                raw_text, _ = await run_adk_agent(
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
                )
                rag_answer = RagAnswer.model_validate(json.loads(raw_text))
            except Exception as exc:
                logger.warning("ADK structured RAG failed: %s", exc)

        if rag_answer is None:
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
                answer=f"Based on \"{top.title}\" (p.{top.page_number}):\n{excerpt} [{best_chunk_idx + 1}]",
                sufficient_context=True,
                citations=[{"chunk_number": best_chunk_idx + 1, "quote": excerpt[:180]}],
            )

        # Server-side citation validation: only allow citations referencing actual retrieved chunks
        valid_sources: List[SourceReference] = []
        seen_chunk_nums = set()
        if rag_answer.sufficient_context:
            for cit in rag_answer.citations:
                num = cit.chunk_number
                if 1 <= num <= len(chunks) and num not in seen_chunk_nums:
                    seen_chunk_nums.add(num)
                    ch = chunks[num - 1]
                    valid_sources.append(
                        SourceReference(
                            chunk_number=num,
                            chunk_id=ch.chunk_id,
                            document_id=ch.document_id,
                            title=ch.title,
                            page=ch.page_number,
                            snippet=(cit.quote or ch.text[:260]).strip(),
                            score=ch.score,
                        )
                    )
            if not valid_sources:
                rag_answer.sufficient_context = False
                rag_answer.answer = (
                    "I don't have enough information in the available documents to answer "
                    "that question reliably."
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
        )
        self.db.add(qa)
        await self.db.commit()
        await self.db.refresh(qa)

        return AskResponse(
            qa_id=qa.id,
            answer=rag_answer.answer,
            sufficient_context=rag_answer.sufficient_context,
            sources=valid_sources,
            trace_id=trace_id,
        )


async def run_index_document_task(document_id: str) -> None:
    """Background task entrypoint using its own DB session."""
    async with async_session_factory() as session:
        service = KnowledgeService(session)
        await service.index_document(document_id)
