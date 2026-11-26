from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

from app.db.models.content import ContentStatus


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    slug: Optional[str] = None
    description: Optional[str] = None


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    description: Optional[str] = None


class CategoryOut(BaseModel):
    id: str
    name: str
    slug: str
    description: Optional[str] = None

    model_config = {"from_attributes": True}


class ContentCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    subtitle: Optional[str] = Field(None, max_length=400)
    slug: Optional[str] = None
    body_html: str = ""
    summary: Optional[str] = None
    cover_image_url: Optional[str] = None
    cover_image_alt: Optional[str] = Field(None, max_length=140)
    cover_image_caption: Optional[str] = None
    cover_image_credit: Optional[str] = Field(None, max_length=120)
    category_id: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class ContentUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    subtitle: Optional[str] = Field(None, max_length=400)
    body_html: Optional[str] = None
    summary: Optional[str] = None
    cover_image_url: Optional[str] = None
    cover_image_alt: Optional[str] = Field(None, max_length=140)
    cover_image_caption: Optional[str] = None
    cover_image_credit: Optional[str] = Field(None, max_length=120)
    category_id: Optional[str] = None
    tags: Optional[List[str]] = None


class ContentOut(BaseModel):
    id: str
    title: str
    subtitle: Optional[str] = None
    slug: str
    body_html: str
    summary: Optional[str] = None
    cover_image_url: Optional[str] = None
    cover_image_alt: Optional[str] = None
    cover_image_caption: Optional[str] = None
    cover_image_width: Optional[int] = None
    cover_image_height: Optional[int] = None
    cover_image_blur: Optional[str] = None
    cover_image_credit: Optional[str] = None
    cover_image_srcset: Dict[str, str] = Field(default_factory=dict)
    status: ContentStatus
    category_id: Optional[str] = None
    author_id: Optional[str] = None
    created_by_agent: bool
    view_count: int = 0
    read_time_minutes: int = 1
    content_version: int = 1
    content_hash: str = ""
    rejection_reason: Optional[str] = None
    ai_summary_bullets: Optional[List[str]] = None
    created_at: datetime
    updated_at: datetime
    published_at: Optional[datetime] = None
    published_by: Optional[str] = None
    tags: List[str] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class ContentListResponse(BaseModel):
    items: List[ContentOut]
    total: int
    page: int
    size: int
