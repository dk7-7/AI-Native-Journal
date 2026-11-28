from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class PublicCategoryOut(BaseModel):
    id: str
    name: str
    slug: str
    description: Optional[str] = None
    article_count: int = 0


class PublicTagOut(BaseModel):
    tag: str
    article_count: int = 0


class PublicArticleCard(BaseModel):
    id: str
    title: str
    subtitle: Optional[str] = None
    slug: str
    summary: Optional[str] = None
    cover_image_url: Optional[str] = None
    cover_image_alt: Optional[str] = None
    cover_image_width: Optional[int] = None
    cover_image_height: Optional[int] = None
    cover_image_blur: Optional[str] = None
    cover_image_credit: Optional[str] = None
    cover_image_srcset: Dict[str, str] = Field(default_factory=dict)
    category_name: Optional[str] = None
    category_slug: Optional[str] = None
    author_name: str = "Editorial Staff"
    read_time_minutes: int = 1
    view_count: int = 0
    published_at: Optional[datetime] = None
    tags: List[str] = Field(default_factory=list)


class PublicArticleDetail(PublicArticleCard):
    body_html: str
    cover_image_caption: Optional[str] = None
    ai_summary_bullets: List[str] = Field(default_factory=list)
    related_articles: List[PublicArticleCard] = Field(default_factory=list)
    prev_article: Optional[PublicArticleCard] = None
    next_article: Optional[PublicArticleCard] = None


class PublicArticleListResponse(BaseModel):
    items: List[PublicArticleCard]
    total: int
    page: int
    size: int


class PublicLandingResponse(BaseModel):
    featured: Optional[PublicArticleCard] = None
    latest: List[PublicArticleCard] = Field(default_factory=list)
    popular: List[PublicArticleCard] = Field(default_factory=list)
    categories: List[PublicCategoryOut] = Field(default_factory=list)
    tags: List[PublicTagOut] = Field(default_factory=list)


class PublicAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)


class PublicAskSource(BaseModel):
    type: Literal["article", "document", "kb"] = "article"
    id: str = ""
    title: str
    slug: str = ""
    page: Optional[int] = None
    section: Optional[str] = None
    excerpt: str = ""


class PublicChatAction(BaseModel):
    label: str
    href: str


class Step(BaseModel):
    title: str
    detail: str
    href: Optional[str] = None


class StructuredAnswer(BaseModel):
    used_passages: List[int] = Field(default_factory=list)
    sufficient_context: bool
    kind: Literal["answer", "workflow", "list", "summary", "refusal"] = "answer"
    headline: str
    flow: List[str] = Field(default_factory=list)
    steps: List[Step] = Field(default_factory=list)
    points: List[str] = Field(default_factory=list)
    body: str = ""
    tip: Optional[str] = None
    actions: List[PublicChatAction] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)


class PublicAskResponse(BaseModel):
    intent: str = "article_qa"
    kind: Literal["answer", "workflow", "list", "summary", "refusal"] = "answer"
    headline: str = ""
    flow: List[str] = Field(default_factory=list)
    steps: List[Step] = Field(default_factory=list)
    points: List[str] = Field(default_factory=list)
    body: str = ""
    tip: Optional[str] = None
    answer: str
    sufficient_context: bool
    confidence: str = "high"
    sources: List[PublicAskSource] = Field(default_factory=list)
    actions: List[PublicChatAction] = Field(default_factory=list)
    suggestions: List[str] = Field(default_factory=list)
    trace_id: Optional[str] = None
    error_code: Optional[str] = None
    # Deprecated aliases kept for one release
    ai_generated: bool = True
    article_title: Optional[str] = None


class PublicChatStructuredAnswer(StructuredAnswer):
    pass


class PublicChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=1000)


class PublicChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=500)
    history: List[PublicChatTurn] = Field(default_factory=list, max_length=6)
    article_slug: Optional[str] = Field(default=None, max_length=200)
    role: Literal["visitor", "user", "editor", "admin"] = "visitor"
    current_route: Optional[str] = Field(default=None, max_length=200)


class PublicTranslateRequest(BaseModel):
    language: str = Field(..., min_length=2, max_length=50)


class PublicTranslateResponse(BaseModel):
    language: str
    bullets: List[str]
    ai_generated: bool = True


class PublicTranslateArticleResponse(BaseModel):
    language: str
    title: str
    text: str
    ai_generated: bool = True
