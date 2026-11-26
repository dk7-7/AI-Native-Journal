from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.db.models.approval import ApprovalStatus


class ApprovalActionRequest(BaseModel):
    notes: Optional[str] = None


class RejectActionRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=1000)


class ApprovalOut(BaseModel):
    id: str
    content_id: str
    content_version: int = 1
    requested_by: str
    status: ApprovalStatus
    reviewer_id: Optional[str] = None
    reviewer_notes: Optional[str] = None
    created_at: datetime
    decided_at: Optional[datetime] = None
    content_title: Optional[str] = None
    content_status: Optional[str] = None

    model_config = {"from_attributes": True}
