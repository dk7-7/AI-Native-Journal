from datetime import datetime
from enum import Enum
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class RagIntent(str, Enum):
    ARTICLE_QA = "article_qa"
    SUMMARIZE = "summarize"
    AGGREGATE = "aggregate"
    PRODUCT_HELP = "product_help"
    CHITCHAT = "chitchat"
    OFF_TOPIC = "off_topic"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RagAnswer(BaseModel):
    sufficient_context: bool
    used_passages: List[int] = Field(default_factory=list)
    answer: str


class UnifiedSource(BaseModel):
    type: Literal["article", "document", "kb"] = "document"
    id: str = ""
    title: str
    slug: str = ""
    page: Optional[int] = None
    section: Optional[str] = None
    excerpt: str = ""
    # Deprecated aliases kept for one release
    chunk_number: Optional[int] = None
    chunk_id: Optional[str] = None
    document_id: Optional[str] = None
    snippet: Optional[str] = None
    score: Optional[float] = None


class UnifiedAction(BaseModel):
    label: str
    href: str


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
    index_stage: Optional[str] = None
    index_progress: int = 0
    chunks_done: int = 0
    chunks_total: int = 0
    index_timings: Optional[dict] = None
    index_error: Optional[str] = None
    embedding_model: str
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    items: List[DocumentResponse]
    total: int


class SourceReference(UnifiedSource):
    pass


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    document_ids: Optional[List[str]] = None
    history: Optional[List[ChatTurn]] = None
    k: int = Field(default=6, ge=1, le=12)


class AskResponse(BaseModel):
    intent: str = "article_qa"
    answer: str
    sufficient_context: bool
    confidence: str = "high"
    sources: List[SourceReference] = Field(default_factory=list)
    actions: List[UnifiedAction] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    trace_id: str
    error_code: Optional[str] = None
    # Deprecated alias kept for one release
    qa_id: str = ""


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
