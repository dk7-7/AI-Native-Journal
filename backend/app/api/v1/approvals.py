from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_roles
from app.db.models.approval import ApprovalStatus
from app.db.models.user import User, UserRole
from app.db.session import get_db
from app.schemas.approval import ApprovalActionRequest, ApprovalOut, RejectActionRequest
from app.services.approval_service import ApprovalService

router = APIRouter(prefix="/approvals", tags=["approvals"])


@router.get("", response_model=List[ApprovalOut])
async def list_approvals(
    status_filter: Optional[ApprovalStatus] = Query(default=None, alias="status"),
    _: User = Depends(require_roles(UserRole.EDITOR, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await ApprovalService(db).list_approvals(status=status_filter)


@router.post("/{approval_id}/approve", response_model=ApprovalOut)
async def approve_request(
    approval_id: str,
    payload: ApprovalActionRequest = ApprovalActionRequest(),
    current_user: User = Depends(require_roles(UserRole.EDITOR, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await ApprovalService(db).approve(approval_id, current_user, notes=payload.notes)


@router.post("/{approval_id}/reject", response_model=ApprovalOut)
async def reject_request(
    approval_id: str,
    payload: RejectActionRequest,
    current_user: User = Depends(require_roles(UserRole.EDITOR, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await ApprovalService(db).reject(approval_id, current_user, reason=payload.reason)
