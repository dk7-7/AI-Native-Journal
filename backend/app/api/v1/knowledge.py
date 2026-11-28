import json
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.extraction import ExtractionError
from app.core.deps import get_current_user
from app.core.errors import NotFoundError, PermissionDenied
from app.db.models.document import Document, QAHistory
from app.db.models.user import User, UserRole
from app.db.session import get_db
from app.repositories.chunk_repo import ChunkRepository
from app.schemas.knowledge import (
    AskRequest,
    AskResponse,
    DocumentListResponse,
    DocumentResponse,
    FeedbackRequest,
    QAHistoryItem,
)
from app.services.knowledge_service import KnowledgeService, run_index_document_task

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _to_doc_response(doc: Document) -> DocumentResponse:
    return DocumentResponse(
        id=doc.id,
        owner_id=doc.owner_id,
        title=doc.title,
        filename=doc.filename,
        mime_type=doc.mime_type,
        file_size=doc.file_size,
        source_type=doc.source_type,
        visibility=doc.visibility,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        index_status=doc.index_status,
        index_stage=doc.index_stage,
        index_progress=doc.index_progress,
        chunks_done=doc.chunks_done,
        chunks_total=doc.chunks_total,
        index_timings=doc.index_timings,
        index_error=doc.index_error,
        embedding_model=doc.embedding_model,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


@router.post(
    "/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    visibility: str = Form(default="private"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    service = KnowledgeService(db)
    try:
        doc = await service.create_document_from_upload(
            owner=current_user,
            filename=file.filename or "document.txt",
            mime_type=file.content_type or "application/octet-stream",
            content=content,
            title=title,
            visibility=visibility,
        )
    except ExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    background_tasks.add_task(run_index_document_task, doc.id)
    return _to_doc_response(doc)


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ChunkRepository(db)
    docs = await repo.list_accessible_documents(current_user, status_filter=status_filter)
    return DocumentListResponse(
        items=[_to_doc_response(d) for d in docs],
        total=len(docs),
    )


@router.post("/documents/{document_id}/reindex", response_model=DocumentResponse)
async def reindex_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ChunkRepository(db)
    doc = await repo.get_accessible_document(document_id, current_user)
    if not doc:
        raise NotFoundError("Document not found")
    if doc.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise PermissionDenied("Only the document owner or admin can reindex")

    doc.index_status = "pending"
    doc.index_error = None
    await db.commit()
    await db.refresh(doc)

    background_tasks.add_task(run_index_document_task, doc.id)
    return _to_doc_response(doc)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repo = ChunkRepository(db)
    doc = await repo.get_accessible_document(document_id, current_user)
    if not doc:
        raise NotFoundError("Document not found")
    if doc.owner_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise PermissionDenied("Only the document owner or admin can delete")

    service = KnowledgeService(db)
    await service.delete_document(doc)
    return None


@router.post("/ask", response_model=AskResponse)
async def ask_knowledge(
    request: Request,
    payload: AskRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = KnowledgeService(db)
    if "text/event-stream" in request.headers.get("accept", "").lower():
        async def _gen():
            async for evt in service.stream_answer_with_rag(
                question=payload.question,
                user=current_user,
                document_ids=payload.document_ids,
                history=payload.history,
                k=payload.k,
            ):
                yield f"data: {json.dumps(evt)}\n\n"
        return StreamingResponse(
            _gen(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return await service.answer_with_rag(
        question=payload.question,
        user=current_user,
        document_ids=payload.document_ids,
        history=payload.history,
        k=payload.k,
    )


@router.post("/ask/stream")
async def ask_knowledge_stream(
    payload: AskRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = KnowledgeService(db)
    async def _gen():
        async for evt in service.stream_answer_with_rag(
            question=payload.question,
            user=current_user,
            document_ids=payload.document_ids,
            history=payload.history,
            k=payload.k,
        ):
            yield f"data: {json.dumps(evt)}\n\n"
    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/history", response_model=List[QAHistoryItem])
async def get_qa_history(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(QAHistory)
        .where(QAHistory.user_id == current_user.id)
        .order_by(QAHistory.created_at.desc())
        .limit(limit)
    )
    res = await db.execute(stmt)
    rows = res.scalars().all()
    return [
        QAHistoryItem(
            id=r.id,
            question=r.question,
            answer=r.answer,
            sufficient_context=r.sufficient_context,
            citations=r.citations,
            feedback=r.feedback,
            trace_id=r.trace_id,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/history/{qa_id}/feedback", response_model=QAHistoryItem)
async def submit_feedback(
    qa_id: str,
    payload: FeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(QAHistory).where(
        QAHistory.id == qa_id, QAHistory.user_id == current_user.id
    )
    res = await db.execute(stmt)
    qa = res.scalar_one_or_none()
    if not qa:
        raise NotFoundError("Q&A record not found")

    qa.feedback = payload.feedback
    await db.commit()
    await db.refresh(qa)
    return QAHistoryItem(
        id=qa.id,
        question=qa.question,
        answer=qa.answer,
        sufficient_context=qa.sufficient_context,
        citations=qa.citations,
        feedback=qa.feedback,
        trace_id=qa.trace_id,
        created_at=qa.created_at,
    )
