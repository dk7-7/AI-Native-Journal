from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class MediaAnalysisResult(BaseModel):
    description: str = Field(..., description="Concise visual description, max 40 words.")
    category: str = Field(..., description="Choose an existing category; choose Others when none is a clear match.")
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    tags: List[str] = Field(default_factory=list, max_length=8)
    objects: List[str] = Field(default_factory=list, max_length=10)
    visual_context: str = Field(default="", description="Scene, mood, and setting.")
    text_in_image: str = Field(default="", description="Any visible OCR text in the image.")
    alt_text: str = Field(default="", description="Accessible alt text, max 140 chars.")


class DocumentAnalysisResult(BaseModel):
    title: str = Field(..., description="Concise document title, max 12 words.")
    summary: str = Field(..., description="2 to 3 complete sentences summarizing the document in your own words, max 60 words.")
    topics: List[str] = Field(default_factory=list, max_length=8)
    suggested_category: str = Field(..., description="Choose an existing category; choose Others when none is a clear match.")
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    language: str = Field(default="en", description="ISO 639-1 language code.")


class MediaAssetResponse(BaseModel):
    id: str
    owner_id: str
    kind: str
    filename: str
    mime_type: str
    file_size: int
    width: Optional[int] = None
    height: Optional[int] = None
    exif: Optional[Dict[str, Any]] = None
    dominant_colors: Optional[List[str]] = None
    ai_description: Optional[str] = None
    ai_category: Optional[str] = None
    ai_tags: Optional[List[str]] = None
    ai_objects: Optional[List[str]] = None
    visual_context: Optional[str] = None
    alt_text: Optional[str] = None
    ocr_text: Optional[str] = None
    analysis_status: str
    analysis_error: Optional[str] = None
    thumbnail_url: Optional[str] = None
    file_url: Optional[str] = None
    score: Optional[float] = None
    created_at: datetime


class MediaListResponse(BaseModel):
    items: List[MediaAssetResponse]
    total: int


class MediaAssetUpdate(BaseModel):
    ai_description: Optional[str] = Field(default=None, max_length=1000)
    ai_category: Optional[str] = Field(default=None, max_length=120)
    ai_tags: Optional[List[str]] = Field(default=None, max_length=15)
    ai_objects: Optional[List[str]] = Field(default=None, max_length=20)
    visual_context: Optional[str] = Field(default=None, max_length=500)
    alt_text: Optional[str] = Field(default=None, max_length=200)
    ocr_text: Optional[str] = Field(default=None, max_length=20000)


class MediaUseAsCoverRequest(BaseModel):
    content_id: str
    alt_text: Optional[str] = Field(default=None, max_length=200)
