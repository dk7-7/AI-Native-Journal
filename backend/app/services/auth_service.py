import base64
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import NotFoundError, PermissionDenied, UnauthorizedError, ValidationError
from app.core.security import (
    create_access_token,
    create_purpose_token,
    decode_purpose_token,
    generate_api_key,
    hash_password,
    hash_token,
    verify_password,
)
from app.db.models.auth_tokens import PasskeyCredential, RefreshToken, UserApiKey
from app.db.models.user import User, UserRole
from app.repositories.user_repo import UserRepository
from app.schemas.auth import ApiKeyCreatedOut, ApiKeyOut, PasskeyOut, TokenResponse, UserOut
from app.services.activity_service import ActivityService
from app.services.email_backend import get_email_backend
from app.services.permissions import get_user_capabilities


def to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        capabilities=get_user_capabilities(user.role),
    )


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.users = UserRepository(db)
        self.activity = ActivityService(db)

    async def _issue_session(self, user: User) -> TokenResponse:
        settings = get_settings()
        access = create_access_token(
            subject=user.id,
            role=user.role.value,
            email=user.email,
        )
        raw_refresh = secrets.token_urlsafe(48)
        rt = RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        self.db.add(rt)
        await self.db.flush()
        return TokenResponse(
            access_token=access,
            refresh_token=raw_refresh,
            user=to_user_out(user),
        )

    async def login(self, email: str, password: str) -> TokenResponse:
        settings = get_settings()
        user = await self.users.get_by_email(email)
        now = datetime.now(timezone.utc)

        if user and user.locked_until:
            locked_until = user.locked_until
            if locked_until.tzinfo is None:
                locked_until = locked_until.replace(tzinfo=timezone.utc)
            if locked_until > now:
                raise PermissionDenied(
                    "Account temporarily locked due to repeated failed login attempts. Try again later."
                )

        if not user or not verify_password(password, user.password_hash):
            if user:
                user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
                if user.failed_login_attempts >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
                    user.locked_until = now + timedelta(
                        minutes=settings.ACCOUNT_LOCKOUT_MINUTES
                    )
                    await self.activity.log(
                        actor_type="user",
                        actor_id=user.id,
                        actor_role=user.role.value,
                        action="user.account_locked",
                        entity_type="user",
                        entity_id=user.id,
                        details={"attempts": user.failed_login_attempts},
                    )
                await self.db.commit()
            raise UnauthorizedError("Invalid email or password")

        if not user.is_active:
            raise PermissionDenied("Account is deactivated")

        user.failed_login_attempts = 0
        user.locked_until = None
        token_resp = await self._issue_session(user)

        await self.activity.log(
            actor_type="user",
            actor_id=user.id,
            actor_role=user.role.value,
            action="user.login",
            entity_type="user",
            entity_id=user.id,
            details={"email": user.email, "role": user.role.value},
        )
        await self.db.commit()
        return token_resp

    async def refresh_session(self, raw_refresh: str) -> TokenResponse:
        if not raw_refresh:
            raise UnauthorizedError("Missing refresh token")
        t_hash = hash_token(raw_refresh)
        res = await self.db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == t_hash)
        )
        rt = res.scalar_one_or_none()
        now = datetime.now(timezone.utc)
        if not rt or rt.revoked_at is not None:
            raise UnauthorizedError("Invalid or revoked refresh token")
        exp = rt.expires_at if rt.expires_at.tzinfo else rt.expires_at.replace(tzinfo=timezone.utc)
        if exp <= now:
            raise UnauthorizedError("Expired refresh token")

        user = await self.users.get_by_id(rt.user_id)
        if not user or not user.is_active:
            raise UnauthorizedError("User account unavailable")

        # Rotate refresh token
        rt.revoked_at = now
        token_resp = await self._issue_session(user)
        await self.db.commit()
        return token_resp

    async def logout_session(self, raw_refresh: Optional[str]) -> None:
        if not raw_refresh:
            return
        t_hash = hash_token(raw_refresh)
        res = await self.db.execute(
            select(RefreshToken).where(
                RefreshToken.token_hash == t_hash, RefreshToken.revoked_at.is_(None)
            )
        )
        rt = res.scalar_one_or_none()
        if rt:
            rt.revoked_at = datetime.now(timezone.utc)
            await self.db.commit()

    async def forgot_password(self, email: str) -> None:
        user = await self.users.get_by_email(email)
        if not user or not user.is_active:
            return
        token = create_purpose_token(user.id, "password_reset", expires_minutes=15)
        settings = get_settings()
        reset_url = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={token}"
        await get_email_backend().send(
            user.email,
            "Reset your AI-Native Journal password",
            f"Use this link within 15 minutes to reset your password:\n{reset_url}",
        )

    async def reset_password(self, token: str, new_password: str) -> None:
        payload = decode_purpose_token(token, "password_reset")
        if not payload:
            raise UnauthorizedError("Invalid or expired password reset token")
        user = await self.users.get_by_id(payload["sub"])
        if not user or not user.is_active:
            raise UnauthorizedError("Account unavailable")
        user.password_hash = hash_password(new_password)
        user.failed_login_attempts = 0
        user.locked_until = None
        await self.activity.log(
            actor_type="user",
            actor_id=user.id,
            actor_role=user.role.value,
            action="user.password_reset",
            entity_type="user",
            entity_id=user.id,
            details={},
        )
        await self.db.commit()

    async def request_magic_link(self, email: str) -> None:
        user = await self.users.get_by_email(email)
        if not user or not user.is_active:
            return
        token = create_purpose_token(user.id, "magic_link", expires_minutes=15)
        settings = get_settings()
        link = f"{settings.FRONTEND_URL.rstrip('/')}/login?magic_token={token}"
        await get_email_backend().send(
            user.email,
            "Your AI-Native Journal sign-in link",
            f"Click this link within 15 minutes to sign in:\n{link}",
        )

    async def verify_magic_link(self, token: str) -> TokenResponse:
        payload = decode_purpose_token(token, "magic_link")
        if not payload:
            raise UnauthorizedError("Invalid or expired magic link")
        user = await self.users.get_by_id(payload["sub"])
        if not user:
            raise UnauthorizedError("User account not found")
        if not user.is_active:
            raise PermissionDenied("Account is deactivated")
        token_resp = await self._issue_session(user)
        await self.activity.log(
            actor_type="user",
            actor_id=user.id,
            actor_role=user.role.value,
            action="user.magic_link_login",
            entity_type="user",
            entity_id=user.id,
            details={},
        )
        await self.db.commit()
        return token_resp

    async def create_api_key(self, user: User, name: str) -> ApiKeyCreatedOut:
        raw_key, prefix, key_hash = generate_api_key()
        row = UserApiKey(
            user_id=user.id,
            name=name.strip(),
            key_prefix=prefix,
            key_hash=key_hash,
            is_active=True,
        )
        self.db.add(row)
        await self.db.commit()
        await self.db.refresh(row)
        return ApiKeyCreatedOut(
            id=row.id,
            name=row.name,
            key_prefix=row.key_prefix,
            is_active=row.is_active,
            last_used_at=row.last_used_at,
            created_at=row.created_at,
            raw_key=raw_key,
        )

    async def list_api_keys(self, user: User) -> List[ApiKeyOut]:
        res = await self.db.execute(
            select(UserApiKey)
            .where(UserApiKey.user_id == user.id)
            .order_by(UserApiKey.created_at.desc())
        )
        return [ApiKeyOut.model_validate(k) for k in res.scalars().all()]

    async def revoke_api_key(self, user: User, key_id: str) -> None:
        res = await self.db.execute(
            select(UserApiKey).where(
                UserApiKey.id == key_id, UserApiKey.user_id == user.id
            )
        )
        row = res.scalar_one_or_none()
        if not row:
            raise NotFoundError("API Key", key_id)
        row.is_active = False
        await self.db.commit()

    def passkey_register_options(self, user: User) -> Dict[str, Any]:
        from webauthn import generate_registration_options, options_to_json

        settings = get_settings()
        options = generate_registration_options(
            rp_id=settings.WEBAUTHN_RP_ID,
            rp_name=settings.WEBAUTHN_RP_NAME,
            user_id=user.id.encode("utf-8"),
            user_name=user.email,
            user_display_name=user.full_name,
        )
        opts_dict = json.loads(options_to_json(options))
        challenge_token = create_purpose_token(
            f"{user.id}:{opts_dict['challenge']}", "passkey_reg", expires_minutes=5
        )
        return {"options": opts_dict, "challenge_token": challenge_token}

    async def passkey_register_verify(
        self, user: User, challenge_token: str, credential: Dict[str, Any], label: str
    ) -> PasskeyOut:
        from webauthn import verify_registration_response
        from webauthn.helpers import base64url_to_bytes

        payload = decode_purpose_token(challenge_token, "passkey_reg")
        if not payload or not str(payload["sub"]).startswith(f"{user.id}:"):
            raise UnauthorizedError("Invalid passkey registration challenge")
        challenge_b64 = str(payload["sub"]).split(":", 1)[1]
        settings = get_settings()
        try:
            verification = verify_registration_response(
                credential=credential,
                expected_challenge=base64url_to_bytes(challenge_b64),
                expected_origin=settings.WEBAUTHN_ORIGIN,
                expected_rp_id=settings.WEBAUTHN_RP_ID,
            )
        except Exception as exc:
            raise ValidationError(f"Passkey verification failed: {exc}") from exc

        cred_id = base64.urlsafe_b64encode(verification.credential_id).decode("ascii").rstrip("=")
        pub_b64 = base64.b64encode(verification.credential_public_key).decode("ascii")
        row = PasskeyCredential(
            user_id=user.id,
            credential_id=cred_id,
            public_key_b64=pub_b64,
            sign_count=verification.sign_count,
            label=label.strip() or "Passkey",
        )
        self.db.add(row)
        await self.db.commit()
        await self.db.refresh(row)
        return PasskeyOut.model_validate(row)

    async def passkey_login_options(self, email: str) -> Dict[str, Any]:
        from webauthn import generate_authentication_options, options_to_json
        from webauthn.helpers.structs import PublicKeyCredentialDescriptor
        from webauthn.helpers import base64url_to_bytes

        user = await self.users.get_by_email(email)
        if not user or not user.is_active:
            raise NotFoundError("Passkey user", email)
        res = await self.db.execute(
            select(PasskeyCredential).where(PasskeyCredential.user_id == user.id)
        )
        creds = res.scalars().all()
        if not creds:
            raise ValidationError("No passkeys registered for this account")
        settings = get_settings()
        options = generate_authentication_options(
            rp_id=settings.WEBAUTHN_RP_ID,
            allow_credentials=[
                PublicKeyCredentialDescriptor(id=base64url_to_bytes(c.credential_id))
                for c in creds
            ],
        )
        opts_dict = json.loads(options_to_json(options))
        challenge_token = create_purpose_token(
            f"{user.id}:{opts_dict['challenge']}", "passkey_auth", expires_minutes=5
        )
        return {"options": opts_dict, "challenge_token": challenge_token}

    async def passkey_login_verify(
        self, email: str, challenge_token: str, credential: Dict[str, Any]
    ) -> TokenResponse:
        from webauthn import verify_authentication_response
        from webauthn.helpers import base64url_to_bytes

        user = await self.users.get_by_email(email)
        if not user or not user.is_active:
            raise UnauthorizedError("Account unavailable")
        payload = decode_purpose_token(challenge_token, "passkey_auth")
        if not payload or not str(payload["sub"]).startswith(f"{user.id}:"):
            raise UnauthorizedError("Invalid passkey authentication challenge")
        challenge_b64 = str(payload["sub"]).split(":", 1)[1]

        cred_raw_id = str(credential.get("id") or "")
        res = await self.db.execute(
            select(PasskeyCredential).where(
                PasskeyCredential.user_id == user.id,
                PasskeyCredential.credential_id == cred_raw_id,
            )
        )
        stored = res.scalar_one_or_none()
        if not stored:
            raise UnauthorizedError("Unknown passkey credential")

        settings = get_settings()
        try:
            verification = verify_authentication_response(
                credential=credential,
                expected_challenge=base64url_to_bytes(challenge_b64),
                expected_origin=settings.WEBAUTHN_ORIGIN,
                expected_rp_id=settings.WEBAUTHN_RP_ID,
                credential_public_key=base64.b64decode(stored.public_key_b64),
                credential_current_sign_count=stored.sign_count,
            )
        except Exception as exc:
            raise UnauthorizedError(f"Passkey verification failed: {exc}") from exc

        stored.sign_count = verification.new_sign_count
        token_resp = await self._issue_session(user)
        await self.db.commit()
        return token_resp

    def sso_providers(self) -> List[Dict[str, Any]]:
        settings = get_settings()
        configured = bool(settings.OIDC_CLIENT_ID and settings.OIDC_DISCOVERY_URL)
        return [
            {
                "id": "oidc",
                "name": "Single Sign-On (OIDC)",
                "configured": configured,
            }
        ]

    def sso_authorize_url(self, provider: str) -> str:
        settings = get_settings()
        if provider != "oidc" or not settings.OIDC_CLIENT_ID or not settings.OIDC_DISCOVERY_URL:
            raise ValidationError("OIDC SSO provider is not configured on this server")
        state = create_purpose_token("sso", "oidc_state", expires_minutes=10)
        params = urlencode(
            {
                "client_id": settings.OIDC_CLIENT_ID,
                "response_type": "code",
                "scope": "openid email profile",
                "redirect_uri": f"{settings.FRONTEND_URL.rstrip('/')}/auth/sso/callback",
                "state": state,
            }
        )
        base = settings.OIDC_DISCOVERY_URL.rstrip("/")
        return f"{base}/authorize?{params}"
