import base64
import logging
from functools import lru_cache
from typing import Optional

logger = logging.getLogger("aicms.crypto")

from cryptography.fernet import Fernet, MultiFernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from app.core.config import get_settings

ENC_MAGIC = b"AICMSENC1:"


def _derive_fernet(raw_secret: str) -> Fernet:
    try:
        if len(raw_secret) == 44:
            return Fernet(raw_secret.encode("ascii"))
    except (ValueError, TypeError) as exc:
        logger.debug("Deriving Fernet key via HKDF: %s", exc)

    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"aicms-at-rest-v1",
        info=b"fernet-key",
    )
    derived = base64.urlsafe_b64encode(hkdf.derive(raw_secret.encode("utf-8")))
    return Fernet(derived)


@lru_cache
def _get_fernet() -> MultiFernet:
    settings = get_settings()
    primary = _derive_fernet((settings.ENCRYPTION_KEY or settings.JWT_SECRET).strip())
    fernets = [primary]
    if settings.ENCRYPTION_PREVIOUS_KEYS:
        for prev in settings.ENCRYPTION_PREVIOUS_KEYS.split(","):
            p = prev.strip()
            if p:
                fernets.append(_derive_fernet(p))
    return MultiFernet(fernets)


def encrypt_bytes(data: bytes) -> bytes:
    """Encrypt raw bytes at rest with authenticated Fernet (AES-CBC + HMAC-SHA256)."""
    if data.startswith(ENC_MAGIC):
        return data
    return ENC_MAGIC + _get_fernet().encrypt(data)


def decrypt_bytes(data: bytes) -> bytes:
    """Decrypt bytes encrypted with encrypt_bytes; passes through legacy plaintext."""
    if not data.startswith(ENC_MAGIC):
        return data
    return _get_fernet().decrypt(data[len(ENC_MAGIC) :])


def encrypt_text(plaintext: Optional[str]) -> Optional[str]:
    if plaintext is None:
        return None
    if plaintext.startswith("AICMSENC1:"):
        return plaintext
    token = _get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")
    return f"AICMSENC1:{token}"


def decrypt_text(ciphertext: Optional[str]) -> Optional[str]:
    if ciphertext is None:
        return None
    if not ciphertext.startswith("AICMSENC1:"):
        return ciphertext
    token = ciphertext[len("AICMSENC1:") :].encode("ascii")
    return _get_fernet().decrypt(token).decode("utf-8")


class EncryptedText(TypeDecorator):
    """SQLAlchemy column type that transparently encrypts/decrypts text at rest."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Optional[str], dialect) -> Optional[str]:
        return encrypt_text(value)

    def process_result_value(self, value: Optional[str], dialect) -> Optional[str]:
        return decrypt_text(value)
