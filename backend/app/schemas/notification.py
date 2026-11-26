from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class NotificationOut(BaseModel):
    id: str
    user_id: str
    type: str
    title: str
    body: str
    link: Optional[str] = None
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None
    actor_id: Optional[str] = None
    is_read: bool
    read_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationListResponse(BaseModel):
    items: List[NotificationOut]
    next_cursor: Optional[str] = None
    unread_count: int


class UnreadCountResponse(BaseModel):
    unread_count: int


class NotificationPreferenceItem(BaseModel):
    category: str
    label: str
    description: str
    in_app: bool = True
    email: bool = False


class NotificationPreferencesResponse(BaseModel):
    items: List[NotificationPreferenceItem]
    email_digest: Literal["off", "daily", "weekly"] = "off"
    quiet_hours_start: Optional[str] = None
    quiet_hours_end: Optional[str] = None


class NotificationPreferenceInput(BaseModel):
    category: Literal["review", "publishing", "account", "documents"]
    in_app: bool = True
    email: bool = False


class NotificationPreferencesUpdate(BaseModel):
    items: List[NotificationPreferenceInput]
    email_digest: Literal["off", "daily", "weekly"] = "off"
    quiet_hours_start: Optional[str] = Field(default=None, max_length=5)
    quiet_hours_end: Optional[str] = Field(default=None, max_length=5)
