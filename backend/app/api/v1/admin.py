from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.db.models.user import User, UserRole
from app.db.session import get_db
from app.schemas.auth import (
    ActiveUpdateRequest,
    AdminCreateEditorRequest,
    RoleChangeOut,
    RoleUpdateRequest,
    UserOut,
)
from app.services.user_service import UserService

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=List[UserOut])
async def list_users(
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await UserService(db).list_users()


@router.post("/editors", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_or_promote_editor(
    payload: AdminCreateEditorRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await UserService(db).create_or_promote_editor(payload, admin)


@router.patch("/users/{user_id}/role", response_model=UserOut)
async def update_user_role(
    user_id: str,
    payload: RoleUpdateRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await UserService(db).set_role(user_id, payload.role, admin)


@router.patch("/users/{user_id}/active", response_model=UserOut)
async def update_user_active(
    user_id: str,
    payload: ActiveUpdateRequest,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await UserService(db).set_active(user_id, payload.is_active, admin)


@router.get("/role-changes", response_model=List[RoleChangeOut])
async def list_role_changes(
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await UserService(db).list_role_changes()
