from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AgentDescriptor(BaseModel):
    name: str
    display_name: str
    description: str
    capabilities: List[str]
    allowed_tools: List[str]
    allowed_roles: List[str]
    status: str


class AgentRunCreate(BaseModel):
    task: str = Field(..., min_length=3, max_length=2000)
    agent_name: Optional[str] = Field(
        default=None,
        description="Optional specialist agent name; omit to let Workflow Coordinator choose.",
    )
    conversation_id: Optional[str] = Field(
        default=None,
        description="Optional conversation thread ID owned by the requesting user.",
    )
    media_ids: List[str] = Field(
        default_factory=list,
        max_length=5,
        description="Optional uploaded MediaAsset IDs (photos or PDF/TXT files) attached to this task.",
    )
    attachments: List[str] = Field(
        default_factory=list,
        max_length=5,
        description="Alias for media_ids.",
    )


class AgentConversationCreate(BaseModel):
    title: Optional[str] = Field(default="New Agent Thread", max_length=200)


class AgentConversationResponse(BaseModel):
    id: str
    user_id: str
    title: str
    created_at: datetime


class AgentRunRetryRequest(BaseModel):
    media_ids: List[str] = Field(default_factory=list, max_length=5)


class AgentPendingActionResponse(BaseModel):
    id: str
    run_id: str
    user_id: str
    action: str
    content_id: Optional[str] = None
    content_title: str
    publish_when_approved: bool = False
    status: str
    reason: Optional[str] = None
    payload_json: Optional[Dict[str, Any]] = None
    created_at: datetime
    expires_at: datetime
    confirmed_at: Optional[datetime] = None


class PlanStep(BaseModel):
    step_id: str
    action: str
    agent: str
    inputs: Dict[str, Any] = Field(default_factory=dict)
    depends_on: List[str] = Field(default_factory=list)
    status: str = "pending"
    detail: Optional[str] = None
    error: Optional[str] = None
    output: Optional[Dict[str, Any]] = None
    verification: Optional[Dict[str, Any]] = None


class AgentRunResponse(BaseModel):
    id: str
    user_id: str
    conversation_id: Optional[str] = None
    agent_name: str
    task: str
    status: str
    plan: Optional[List[Dict[str, Any]]] = None
    steps: List[Dict[str, Any]]
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    trace_id: str
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    model_used: Optional[str] = None
    token_usage: Optional[Dict[str, Any]] = None
    pending_action: Optional[AgentPendingActionResponse] = None
    created_at: datetime


class AgentRunListResponse(BaseModel):
    items: List[AgentRunResponse]
    total: int


class AIActivityStatusResponse(BaseModel):
    recent_runs: List[AgentRunResponse]
    total_runs: int
    succeeded_runs: int
    success_rate: float
    active_indexing_jobs: int
    active_media_jobs: int


class AdminAgentRunItem(BaseModel):
    id: str
    user_id: str
    user_name: str
    user_email: str
    agent_name: str
    task: str
    status: str
    duration_ms: Optional[int] = None
    created_at: datetime


class AdminAgentRunListResponse(BaseModel):
    items: List[AdminAgentRunItem]
    total: int
    page: int
    size: int


class AdminAgentRunDetail(BaseModel):
    id: str
    user_id: str
    user_name: str
    user_email: str
    agent_name: str
    task: str
    status: str
    plan: Optional[List[Dict[str, Any]]] = None
    steps: List[Dict[str, Any]]
    error: Optional[str] = None
    result_summary: Optional[str] = None
    duration_ms: Optional[int] = None
    created_at: datetime
