from fastapi import APIRouter, Request

from app.api.v1 import (
    activity,
    admin,
    admin_agents,
    admin_assistant,
    agents,
    ai_assist,
    approvals,
    auth,
    categories,
    content,
    dashboard,
    knowledge,
    media,
    notifications,
    public,
)
from mcp_server.server import mcp_router

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(admin_agents.router)
api_router.include_router(admin_assistant.router)
api_router.include_router(dashboard.router)
api_router.include_router(content.router)
api_router.include_router(categories.router)
api_router.include_router(ai_assist.router)
api_router.include_router(approvals.router)
api_router.include_router(activity.router)
api_router.include_router(knowledge.router)
api_router.include_router(media.router)
api_router.include_router(agents.router)
api_router.include_router(mcp_router)
api_router.include_router(notifications.router)
api_router.include_router(public.router)


@api_router.get("/health", tags=["health"])
async def health_check(request: Request):
    checks = getattr(request.app.state, "health_checks", None)
    if checks is None:
        return {"status": "ok"}
    return {"status": "ok", "checks": checks}
