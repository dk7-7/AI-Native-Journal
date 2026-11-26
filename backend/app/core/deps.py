from datetime import datetime, timezone
from typing import Callable, Optional

from fastapi import Cookie, Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import PermissionDenied, UnauthorizedError
from app.core.security import decode_access_token, hash_token
from app.db.models.auth_tokens import UserApiKey
from app.db.models.user import User, UserRole
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    aicms_access_token: Optional[str] = Cookie(default=None),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
) -> User:
    if x_api_key:
        key_hash = hash_token(x_api_key.strip())
        key_res = await db.execute(
            select(UserApiKey).where(
                UserApiKey.key_hash == key_hash,
                UserApiKey.is_active.is_(True),
            )
        )
        api_key = key_res.scalar_one_or_none()
        if not api_key:
            raise UnauthorizedError("Invalid or revoked API key")
        user_res = await db.execute(select(User).where(User.id == api_key.user_id))
        user = user_res.scalar_one_or_none()
        if not user:
            raise UnauthorizedError("User account not found")
        if not user.is_active:
            raise PermissionDenied("User account is deactivated")
        api_key.last_used_at = datetime.now(timezone.utc)
        await db.commit()
        return user

    raw_token = credentials.credentials if credentials else aicms_access_token
    if not raw_token:
        raise UnauthorizedError("Missing authentication token")

    payload = decode_access_token(raw_token)
    if not payload or "sub" not in payload:
        raise UnauthorizedError("Invalid or expired authentication token")

    stmt = select(User).where(User.id == payload["sub"])
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()
    if not user:
        raise UnauthorizedError("User account not found")
    if not user.is_active:
        raise PermissionDenied("User account is deactivated")
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    async def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if not current_user.is_active or current_user.role not in allowed_roles:
            raise PermissionDenied(
                f"Role '{current_user.role.value}' is not authorized for this action"
            )
        return current_user

    return role_checker


# Alias for compatibility
require_role = require_roles
