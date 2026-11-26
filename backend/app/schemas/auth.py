from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, EmailStr, Field

from app.db.models.user import UserRole


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    """Public registration accepts ONLY email, password, full_name. Never role."""
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=150)

    model_config = {"extra": "ignore"}


class AdminCreateEditorRequest(BaseModel):
    email: EmailStr
    password: str = Field(default="Editor12345!", min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=150)


class RoleUpdateRequest(BaseModel):
    role: UserRole


class ActiveUpdateRequest(BaseModel):
    is_active: bool


class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime
    capabilities: Dict[str, bool] = Field(default_factory=dict)

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    user: UserOut


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10)
    new_password: str = Field(..., min_length=8, max_length=128)


class MagicLinkRequest(BaseModel):
    email: EmailStr


class MagicLinkVerifyRequest(BaseModel):
    token: str = Field(..., min_length=10)


class ApiKeyCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)


class ApiKeyOut(BaseModel):
    id: str
    name: str
    key_prefix: str
    is_active: bool
    last_used_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ApiKeyCreatedOut(ApiKeyOut):
    raw_key: str


class PasskeyRegisterVerifyRequest(BaseModel):
    challenge_token: str
    credential: Dict[str, Any]
    label: str = Field(default="Passkey", max_length=100)


class PasskeyLoginOptionsRequest(BaseModel):
    email: EmailStr


class PasskeyLoginVerifyRequest(BaseModel):
    email: EmailStr
    challenge_token: str
    credential: Dict[str, Any]


class PasskeyOut(BaseModel):
    id: str
    label: str
    created_at: datetime

    model_config = {"from_attributes": True}


class RoleChangeOut(BaseModel):
    id: str
    target_user_id: str
    old_role: str
    new_role: str
    changed_by: str
    created_at: datetime

    model_config = {"from_attributes": True}
