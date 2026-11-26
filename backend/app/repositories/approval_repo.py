from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.approval import Approval, ApprovalStatus


class ApprovalRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, approval_id: str) -> Optional[Approval]:
        res = await self.db.execute(select(Approval).where(Approval.id == approval_id))
        return res.scalar_one_or_none()

    async def get_pending_for_content(self, content_id: str) -> Optional[Approval]:
        res = await self.db.execute(
            select(Approval).where(
                Approval.content_id == content_id,
                Approval.status == ApprovalStatus.PENDING,
            )
        )
        return res.scalar_one_or_none()

    async def list_by_status(self, status: Optional[ApprovalStatus] = None) -> List[Approval]:
        stmt = select(Approval).order_by(Approval.created_at.desc())
        if status:
            stmt = stmt.where(Approval.status == status)
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def count_pending(self) -> int:
        res = await self.db.execute(
            select(func.count()).select_from(Approval).where(Approval.status == ApprovalStatus.PENDING)
        )
        return int(res.scalar_one())

    async def create(self, approval: Approval) -> Approval:
        self.db.add(approval)
        await self.db.flush()
        return approval
