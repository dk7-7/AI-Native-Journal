from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class DocumentResponse(BaseModel):
    id: str
    owner_id: str
    title: str
    filename: str
    mime_type: str
    file_size: int
    source_type: str
    visibility: str
    page_count: int
    chunk_count: int
    index_status: str
    index_error: Optional[str] = None
    embedding_model: str
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    items: List[DocumentResponse]
    total: int


class Citation(BaseModel):
    chunk_number: int
    quote: Optional[str] = None


class RagAnswer(BaseModel):
    answer: str
    sufficient_context: bool
    citations: List[Citation] = Field(default_factory=list)


class SourceReference(BaseModel):
    chunk_number: int
    chunk_id: str
    document_id: str
    title: str
    page: int
    snippet: str
    score: float


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    document_ids: Optional[List[str]] = None
    history: Optional[List[ChatTurn]] = None
    k: int = Field(default=6, ge=1, le=12)


class AskResponse(BaseModel):
    qa_id: str
    answer: str
    sufficient_context: bool
    sources: List[SourceReference]
    trace_id: str


class QAHistoryItem(BaseModel):
    id: str
    question: str
    answer: str
    sufficient_context: bool
    citations: List[dict]
    feedback: Optional[int] = None
    trace_id: str
    created_at: datetime


class FeedbackRequest(BaseModel):
    feedback: Literal[-1, 1]
