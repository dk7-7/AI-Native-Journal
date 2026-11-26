from typing import List

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationError
from app.core.security import hash_password
from app.db.models.role_change import RoleChange
from app.db.models.user import User, UserRole
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    AdminCreateEditorRequest,
    RegisterRequest,
    RoleChangeOut,
    UserOut,
)
from app.services.activity_service import ActivityService
from app.services.auth_service import to_user_out
from app.services.notification_service import NotificationService


class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.users = UserRepository(db)
        self.activity = ActivityService(db)

    async def register_user(self, payload: RegisterRequest) -> UserOut:
        """Public self-registration: ALWAYS creates role='user'."""
        existing = await self.users.get_by_email(payload.email)
        if existing:
            raise ConflictError("An account with this email already exists")

        user = User(
            email=payload.email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            role=UserRole.USER,
            is_active=True,
        )
        await self.users.create(user)
        await self.activity.log(
            actor_type="user",
            actor_id=user.id,
            actor_role=UserRole.USER.value,
            action="user.register",
            entity_type="user",
            entity_id=user.id,
            details={"email": user.email},
        )
        await NotificationService(self.db).notify(
            [user.id],
            "welcome",
            {},
            link="/content/new",
            entity_type="user",
            entity_id=user.id,
            actor_id=None,
        )
        await self.db.commit()
        await self.db.refresh(user)
        return to_user_out(user)

    async def list_users(self) -> List[UserOut]:
        rows = await self.users.list_all()
        return [to_user_out(u) for u in rows]

    async def create_or_promote_editor(
        self, payload: AdminCreateEditorRequest, admin: User
    ) -> UserOut:
        if admin.role != UserRole.ADMIN:
            raise PermissionDenied("Only admin can create or promote editors")

        existing = await self.users.get_by_email(payload.email)
        if existing:
            if existing.role == UserRole.ADMIN:
                raise PermissionDenied("Cannot change admin role")
            old_role = existing.role.value
            existing.role = UserRole.EDITOR
            await self.users.add_role_change(
                RoleChange(
                    target_user_id=existing.id,
                    old_role=old_role,
                    new_role=UserRole.EDITOR.value,
                    changed_by=admin.id,
                )
            )
            await self.activity.log(
                "user",
                admin.id,
                "admin.promote_editor",
                "user",
                existing.id,
                {"old_role": old_role, "new_role": "editor"},
                actor_role=admin.role.value,
            )
            await self.db.commit()
            await self.db.refresh(existing)
            return to_user_out(existing)

        editor = User(
            email=payload.email,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            role=UserRole.EDITOR,
            is_active=True,
            created_by=admin.id,
        )
        await self.users.create(editor)
        await self.activity.log(
            "user",
            admin.id,
            "admin.create_editor",
            "user",
            editor.id,
            {"email": editor.email},
            actor_role=admin.role.value,
        )
        await self.db.commit()
        await self.db.refresh(editor)
        return to_user_out(editor)

    async def set_role(self, target_user_id: str, new_role: UserRole, admin: User) -> UserOut:
        """Enforces single-admin rule: only user <-> editor transitions are allowed."""
        if admin.role != UserRole.ADMIN:
            raise PermissionDenied("Only admin can change user roles")
        if new_role == UserRole.ADMIN:
            raise PermissionDenied("Cannot assign admin role; only one admin is permitted")

        target = await self.users.get_by_id(target_user_id)
        if not target:
            raise NotFoundError("User", target_user_id)
        if target.role == UserRole.ADMIN:
            raise PermissionDenied("Cannot demote or modify the admin account")

        old_role = target.role.value
        if old_role == new_role.value:
            return to_user_out(target)

        target.role = new_role
        await self.users.add_role_change(
            RoleChange(
                target_user_id=target.id,
                old_role=old_role,
                new_role=new_role.value,
                changed_by=admin.id,
            )
        )
        await self.activity.log(
            "user",
            admin.id,
            "admin.role_change",
            "user",
            target.id,
            {"old_role": old_role, "new_role": new_role.value},
            actor_role=admin.role.value,
        )
        await NotificationService(self.db).notify(
            [target.id],
            "role_changed",
            {"new_role": new_role.value},
            link="/dashboard",
            entity_type="user",
            entity_id=target.id,
            actor_id=admin.id,
        )
        await self.db.commit()
        await self.db.refresh(target)
        return to_user_out(target)

    async def set_active(self, target_user_id: str, is_active: bool, admin: User) -> UserOut:
        if admin.role != UserRole.ADMIN:
            raise PermissionDenied("Only admin can activate or deactivate accounts")
        if target_user_id == admin.id:
            raise ValidationError("Admin cannot deactivate their own account")

        target = await self.users.get_by_id(target_user_id)
        if not target:
            raise NotFoundError("User", target_user_id)
        if target.role == UserRole.ADMIN:
            raise PermissionDenied("Admin account cannot be deactivated")

        target.is_active = is_active
        await self.activity.log(
            "user",
            admin.id,
            "admin.set_active",
            "user",
            target.id,
            {"is_active": is_active},
            actor_role=admin.role.value,
        )
        await NotificationService(self.db).notify(
            [target.id],
            "account_status_changed",
            {"is_active": is_active},
            link="/dashboard",
            entity_type="user",
            entity_id=target.id,
            actor_id=admin.id,
        )
        await self.db.commit()
        await self.db.refresh(target)
        return to_user_out(target)

    async def list_role_changes(self) -> List[RoleChangeOut]:
        rows = await self.users.list_role_changes()
        return [RoleChangeOut.model_validate(r) for r in rows]
