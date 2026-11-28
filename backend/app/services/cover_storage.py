import logging
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict

import httpx

from app.core.config import get_settings
from app.core.crypto import encrypt_bytes

logger = logging.getLogger("aicms.storage")
_UUID_PREFIX_RE = re.compile(r"([0-9a-f]{32})-(?:1600|800|400)\.webp$")


class StorageBackend(ABC):
    """Abstract storage backend for article cover image variants."""

    @abstractmethod
    async def save_variants(self, prefix: str, variants: Dict[str, bytes]) -> Dict[str, str]:
        """Persist {size_label: webp_bytes} and return {size_label: public_url}."""

    @abstractmethod
    async def delete_variants(self, cover_image_url: str | None) -> None:
        """Delete all variants associated with an existing cover_image_url."""


class LocalCoverStorage(StorageBackend):
    def __init__(self, covers_dir: Path) -> None:
        self.covers_dir = covers_dir
        self.covers_dir.mkdir(parents=True, exist_ok=True)

    async def save_variants(self, prefix: str, variants: Dict[str, bytes]) -> Dict[str, str]:
        urls: Dict[str, str] = {}
        for label, data in variants.items():
            filename = f"{prefix}-{label}.webp"
            target = self.covers_dir / filename
            target.write_bytes(encrypt_bytes(data))
            urls[label] = f"/api/v1/public/covers/{filename}"
        return urls

    async def delete_variants(self, cover_image_url: str | None) -> None:
        if not cover_image_url:
            return
        m = _UUID_PREFIX_RE.search(cover_image_url)
        if not m:
            return
        prefix = m.group(1)
        for label in ("1600", "800", "400"):
            path = self.covers_dir / f"{prefix}-{label}.webp"
            if path.exists():
                try:
                    path.unlink()
                except OSError as exc:
                    logger.warning("Failed to remove local cover %s: %s", path, exc)


class SupabaseCoverStorage(StorageBackend):
    def __init__(self, supabase_url: str, secret_key: str, bucket: str) -> None:
        self.base_url = supabase_url.rstrip("/")
        self.secret_key = secret_key
        self.bucket = bucket

    async def save_variants(self, prefix: str, variants: Dict[str, bytes]) -> Dict[str, str]:
        urls: Dict[str, str] = {}
        headers = {
            "Authorization": f"Bearer {self.secret_key}",
            "apikey": self.secret_key,
            "Content-Type": "image/webp",
            "x-upsert": "true",
        }
        async with httpx.AsyncClient(timeout=20.0) as client:
            for label, data in variants.items():
                filename = f"{prefix}-{label}.webp"
                upload_url = f"{self.base_url}/storage/v1/object/{self.bucket}/{filename}"
                resp = await client.post(upload_url, headers=headers, content=data)
                resp.raise_for_status()
                urls[label] = f"{self.base_url}/storage/v1/object/public/{self.bucket}/{filename}"
        return urls

    async def delete_variants(self, cover_image_url: str | None) -> None:
        if not cover_image_url:
            return
        m = _UUID_PREFIX_RE.search(cover_image_url)
        if not m:
            return
        prefix = m.group(1)
        headers = {
            "Authorization": f"Bearer {self.secret_key}",
            "apikey": self.secret_key,
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            try:
                await client.request(
                    "DELETE",
                    f"{self.base_url}/storage/v1/object/{self.bucket}",
                    headers=headers,
                    json={"prefixes": [f"{prefix}-{lbl}.webp" for lbl in ("1600", "800", "400")]},
                )
            except Exception as exc:
                logger.warning("Failed to delete Supabase cover variants: %s", exc)


def get_cover_storage() -> StorageBackend:
    settings = get_settings()
    mode = (settings.COVER_STORAGE_BACKEND or settings.effective_storage_backend).lower()
    if settings.is_production and mode != "supabase":
        raise RuntimeError("COVER_STORAGE_BACKEND must be 'supabase' in production.")
    if mode == "supabase":
        if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
            raise RuntimeError("SUPABASE_URL and SUPABASE_SECRET_KEY are required for supabase cover storage.")
        return SupabaseCoverStorage(
            supabase_url=settings.SUPABASE_URL,
            secret_key=settings.SUPABASE_SECRET_KEY,
            bucket=settings.SUPABASE_STORAGE_BUCKET,
        )
    return LocalCoverStorage(settings.upload_path / "covers")
