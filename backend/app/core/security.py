import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import jwt
from jwt.exceptions import PyJWTError
from pwdlib import PasswordHash

from app.core.config import get_settings

settings = get_settings()
password_hash = PasswordHash.recommended()


def hash_password(plain_password: str) -> str:
    return password_hash.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)


def hash_token(raw_token: str) -> str:
    """One-way SHA-256 hash for refresh tokens and API keys stored in DB."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_api_key() -> tuple[str, str, str]:
    """Return (raw_key, key_prefix, key_hash)."""
    raw = f"aicms_{secrets.token_urlsafe(32)}"
    return raw, raw[:12], hash_token(raw)


def _all_jwt_secrets() -> List[str]:
    curr = get_settings()
    items = [curr.JWT_SECRET]
    if curr.JWT_PREVIOUS_SECRETS:
        items.extend(s.strip() for s in curr.JWT_PREVIOUS_SECRETS.split(",") if s.strip())
    return items


def create_access_token(
    subject: str,
    role: str,
    email: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    curr = get_settings()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=curr.JWT_EXPIRE_MINUTES)
    )
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role,
        "email": email,
        "exp": expire,
    }
    return jwt.encode(payload, curr.JWT_SECRET, algorithm=curr.JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    curr = get_settings()
    for secret in _all_jwt_secrets():
        try:
            return jwt.decode(token, secret, algorithms=[curr.JWT_ALGORITHM])
        except PyJWTError:
            continue
    return None


def create_purpose_token(subject: str, purpose: str, expires_minutes: int = 15) -> str:
    curr = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    payload: Dict[str, Any] = {
        "sub": subject,
        "purpose": purpose,
        "jti": secrets.token_hex(12),
        "exp": expire,
    }
    return jwt.encode(payload, curr.JWT_SECRET, algorithm=curr.JWT_ALGORITHM)


def decode_purpose_token(token: str, expected_purpose: str) -> Optional[Dict[str, Any]]:
    payload = decode_access_token(token)
    if not payload or payload.get("purpose") != expected_purpose or "sub" not in payload:
        return None
    return payload
