from typing import Optional

from fastapi import APIRouter, Body, Depends, File, Query, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.public import limiter
from app.core.deps import get_current_user, require_roles
from app.db.models.content import ContentStatus
from app.db.models.user import User, UserRole
from app.db.session import get_db
from app.schemas.content import ContentCreate, ContentListResponse, ContentOut, ContentUpdate
from app.services.content_service import ContentService

router = APIRouter(prefix="/content", tags=["content"])


@router.get("", response_model=ContentListResponse)
async def list_content(
    status_filter: Optional[ContentStatus] = Query(default=None, alias="status"),
    category_id: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=15, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items, total = await ContentService(db).list_content(
        actor=current_user,
        status=status_filter,
        category_id=category_id,
        search=search,
        page=page,
        size=size,
    )
    return ContentListResponse(items=items, total=total, page=page, size=size)


@router.post("", response_model=ContentOut, status_code=status.HTTP_201_CREATED)
async def create_content(
    payload: ContentCreate,
    current_user: User = Depends(require_roles(UserRole.USER)),
    db: AsyncSession = Depends(get_db),
):
    return await ContentService(db).create_content(
        payload=payload, actor=current_user, created_by_agent=False
    )


@router.get("/{content_id}", response_model=ContentOut)
async def get_content(
    content_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await ContentService(db).get_content(content_id, current_user)


@router.patch("/{content_id}", response_model=ContentOut)
async def update_content(
    content_id: str,
    payload: ContentUpdate,
    current_user: User = Depends(require_roles(UserRole.USER)),
    db: AsyncSession = Depends(get_db),
):
    return await ContentService(db).update_content(content_id, payload, current_user)


@router.delete("/{content_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_content(
    content_id: str,
    current_user: User = Depends(require_roles(UserRole.USER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    await ContentService(db).soft_delete_content(content_id, current_user)


@router.post("/{content_id}/cover", response_model=ContentOut)
@limiter.limit("10/minute")
async def upload_cover(
    request: Request,
    content_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(UserRole.USER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    raw = await file.read()
    return await ContentService(db).upload_cover(
        content_id=content_id,
        raw=raw,
        filename=file.filename,
        content_type=file.content_type,
        actor=current_user,
    )


@router.delete("/{content_id}/cover", response_model=ContentOut)
async def delete_cover(
    content_id: str,
    current_user: User = Depends(require_roles(UserRole.USER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await ContentService(db).remove_cover(content_id=content_id, actor=current_user)


@router.post("/{content_id}/submit", response_model=ContentOut)
async def submit_for_approval(
    content_id: str,
    current_user: User = Depends(require_roles(UserRole.USER)),
    db: AsyncSession = Depends(get_db),
):
    return await ContentService(db).submit_for_approval(content_id, current_user)


class PublishCoverMeta(BaseModel):
    cover_image_alt: Optional[str] = Field(default=None, max_length=140)
    cover_image_credit: Optional[str] = Field(default=None, max_length=120)


@router.post("/{content_id}/publish", response_model=ContentOut)
async def publish_content(
    content_id: str,
    payload: Optional[PublishCoverMeta] = Body(default=None),
    current_user: User = Depends(require_roles(UserRole.USER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await ContentService(db).publish_content(
        content_id,
        current_user,
        cover_image_alt=payload.cover_image_alt if payload else None,
        cover_image_credit=payload.cover_image_credit if payload else None,
    )


@router.post("/{content_id}/unpublish", response_model=ContentOut)
async def unpublish_content(
    content_id: str,
    current_user: User = Depends(require_roles(UserRole.USER, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await ContentService(db).unpublish_content(content_id, current_user)
