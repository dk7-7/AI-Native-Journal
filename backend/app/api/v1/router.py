from fastapi import APIRouter

from app.api.v1 import (
    activity,
    admin,
    ai_assist,
    approvals,
    auth,
    categories,
    content,
    dashboard,
    knowledge,
    notifications,
    public,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(dashboard.router)
api_router.include_router(content.router)
api_router.include_router(categories.router)
api_router.include_router(ai_assist.router)
api_router.include_router(approvals.router)
api_router.include_router(activity.router)
api_router.include_router(knowledge.router)
api_router.include_router(notifications.router)
api_router.include_router(public.router)


@api_router.get("/health", tags=["health"])
async def health_check():
    return {"status": "ok"}
