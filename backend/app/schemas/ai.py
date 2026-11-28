from typing import List, Optional

from pydantic import BaseModel, Field


class AIGenerateRequest(BaseModel):
    topic: str = Field(..., min_length=3, max_length=1000)
    tone: str = "editorial, clear, authoritative"
    word_count: int = Field(default=400, ge=100, le=2000)
    category_id: Optional[str] = None
    save_as_draft: bool = True


class ContentDraft(BaseModel):
    title: str
    summary: str
    body_html: str
    tags: List[str] = Field(default_factory=list)
    suggested_category: str = "Others"
    category_confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class AIGenerateResponse(BaseModel):
    draft: ContentDraft
    content_id: Optional[str] = None
    created_by_agent: bool = True
    model_used: str
