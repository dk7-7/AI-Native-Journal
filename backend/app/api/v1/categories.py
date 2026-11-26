from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_roles
from app.db.models.user import User, UserRole
from app.db.session import get_db
from app.schemas.content import CategoryCreate, CategoryOut, CategoryUpdate
from app.services.content_service import ContentService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=List[CategoryOut])
async def list_categories(
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await ContentService(db).list_categories()


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate,
    current_user: User = Depends(require_roles(UserRole.EDITOR, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await ContentService(db).create_category(payload, current_user)


@router.patch("/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: str,
    payload: CategoryUpdate,
    current_user: User = Depends(require_roles(UserRole.EDITOR, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await ContentService(db).update_category(category_id, payload, current_user)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: str,
    current_user: User = Depends(require_roles(UserRole.EDITOR, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    await ContentService(db).delete_category(category_id, current_user)
