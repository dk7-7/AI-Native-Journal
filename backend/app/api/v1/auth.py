from typing import List, Optional

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.auth import (
    ApiKeyCreatedOut,
    ApiKeyCreateRequest,
    ApiKeyOut,
    ForgotPasswordRequest,
    LoginRequest,
    MagicLinkRequest,
    MagicLinkVerifyRequest,
    PasskeyLoginOptionsRequest,
    PasskeyLoginVerifyRequest,
    PasskeyOut,
    PasskeyRegisterVerifyRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserOut,
)
from app.services.auth_service import AuthService, to_user_out
from app.services.user_service import UserService

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookies(response: Response, token_resp: TokenResponse) -> None:
    settings = get_settings()
    secure = settings.ENVIRONMENT.lower() == "production"
    response.set_cookie(
        key="aicms_access_token",
        value=token_resp.access_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=settings.JWT_EXPIRE_MINUTES * 60,
        path="/",
    )
    if token_resp.refresh_token:
        response.set_cookie(
            key="aicms_refresh_token",
            value=token_resp.refresh_token,
            httponly=True,
            secure=secure,
            samesite="lax",
            max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            path="/api/v1/auth",
        )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("aicms_access_token", path="/")
    response.delete_cookie("aicms_refresh_token", path="/api/v1/auth")


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def register(
    request: Request,
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    return await UserService(db).register_user(payload)


@router.post("/login", response_model=TokenResponse)
@limiter.limit("20/minute")
async def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    token_resp = await AuthService(db).login(payload.email, payload.password)
    _set_auth_cookies(response, token_resp)
    return token_resp


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit("30/minute")
async def refresh_token(
    request: Request,
    response: Response,
    payload: Optional[RefreshRequest] = None,
    aicms_refresh_token: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    raw = (payload.refresh_token if payload else None) or aicms_refresh_token or ""
    token_resp = await AuthService(db).refresh_session(raw)
    _set_auth_cookies(response, token_resp)
    return token_resp


@router.post("/logout")
async def logout(
    response: Response,
    payload: Optional[RefreshRequest] = None,
    aicms_refresh_token: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    raw = (payload.refresh_token if payload else None) or aicms_refresh_token
    await AuthService(db).logout_session(raw)
    _clear_auth_cookies(response)
    return {"logged_out": True}


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)):
    return to_user_out(current_user)


@router.post("/forgot-password")
@limiter.limit("5/minute")
async def forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    await AuthService(db).forgot_password(payload.email)
    return {"message": "If an active account exists for that email, a reset link has been sent."}


@router.post("/reset-password")
@limiter.limit("10/minute")
async def reset_password(
    request: Request,
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    await AuthService(db).reset_password(payload.token, payload.new_password)
    return {"message": "Password updated successfully."}


@router.post("/magic-link")
@limiter.limit("5/minute")
async def request_magic_link(
    request: Request,
    payload: MagicLinkRequest,
    db: AsyncSession = Depends(get_db),
):
    await AuthService(db).request_magic_link(payload.email)
    return {"message": "If an active account exists for that email, a sign-in link has been sent."}


@router.post("/magic-link/verify", response_model=TokenResponse)
@limiter.limit("15/minute")
async def verify_magic_link(
    request: Request,
    response: Response,
    payload: MagicLinkVerifyRequest,
    db: AsyncSession = Depends(get_db),
):
    token_resp = await AuthService(db).verify_magic_link(payload.token)
    _set_auth_cookies(response, token_resp)
    return token_resp


@router.get("/api-keys", response_model=List[ApiKeyOut])
async def list_api_keys(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AuthService(db).list_api_keys(current_user)


@router.post("/api-keys", response_model=ApiKeyCreatedOut, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: ApiKeyCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AuthService(db).create_api_key(current_user, payload.name)


@router.delete("/api-keys/{key_id}")
async def revoke_api_key(
    key_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await AuthService(db).revoke_api_key(current_user, key_id)
    return {"revoked": True}


@router.post("/passkeys/register/options")
async def passkey_register_options(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return AuthService(db).passkey_register_options(current_user)


@router.post("/passkeys/register/verify", response_model=PasskeyOut)
async def passkey_register_verify(
    payload: PasskeyRegisterVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await AuthService(db).passkey_register_verify(
        current_user, payload.challenge_token, payload.credential, payload.label
    )


@router.post("/passkeys/login/options")
@limiter.limit("15/minute")
async def passkey_login_options(
    request: Request,
    payload: PasskeyLoginOptionsRequest,
    db: AsyncSession = Depends(get_db),
):
    return await AuthService(db).passkey_login_options(payload.email)


@router.post("/passkeys/login/verify", response_model=TokenResponse)
@limiter.limit("15/minute")
async def passkey_login_verify(
    request: Request,
    response: Response,
    payload: PasskeyLoginVerifyRequest,
    db: AsyncSession = Depends(get_db),
):
    token_resp = await AuthService(db).passkey_login_verify(
        payload.email, payload.challenge_token, payload.credential
    )
    _set_auth_cookies(response, token_resp)
    return token_resp


@router.get("/sso/providers")
async def list_sso_providers(db: AsyncSession = Depends(get_db)):
    return {"providers": AuthService(db).sso_providers()}


@router.get("/sso/{provider}/authorize")
async def sso_authorize(provider: str, db: AsyncSession = Depends(get_db)):
    return {"authorize_url": AuthService(db).sso_authorize_url(provider)}
