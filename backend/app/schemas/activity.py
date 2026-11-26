from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ActivityLogOut(BaseModel):
    id: str
    actor_type: str
    actor_id: str
    actor_role: Optional[str] = None
    action: str
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    details_json: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DashboardArticleCounts(BaseModel):
    drafts: int = 0
    pending_review: int = 0
    approved: int = 0
    published: int = 0


class DashboardRecentItem(BaseModel):
    id: str
    title: str
    status: str
    content_version: int = 1
    updated_at: datetime
    author_id: str
    author_name: Optional[str] = None
    cover_image_url: Optional[str] = None
    cover_image_blur: Optional[str] = None
    cover_image_srcset: Optional[Dict[str, str]] = None


class DashboardStatsOut(BaseModel):
    scope: Literal["own", "all"]
    stats: DashboardArticleCounts
    recent: List[DashboardRecentItem] = Field(default_factory=list)
    review_queue_count: Optional[int] = None
    needs_review: List[DashboardRecentItem] = Field(default_factory=list)
    content_by_status: Dict[str, int]
    pending_approvals: int
    total_categories: int
    total_content: int
