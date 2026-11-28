"""Object storage abstraction for encrypted knowledge uploads (Supabase Storage + local test fallback)."""

import asyncio
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger("aicms.storage")


class FileStorageBackend(ABC):
    @abstractmethod
    async def put(
        self, object_path: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        ...

    @abstractmethod
    async def get(self, object_path: str) -> bytes:
        ...

    @abstractmethod
    async def delete(self, object_path: str) -> None:
        ...

    @abstractmethod
    async def exists(self, object_path: str) -> bool:
        ...

    async def create_signed_url(self, object_path: str, expires_in: int = 60) -> Optional[str]:
        return None


class LocalFileStorageBackend(FileStorageBackend):
    """Local filesystem storage (for unit/integration tests only)."""

    def __init__(self, base_dir: Path) -> None:
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve(self, object_path: str) -> Path:
        p = Path(object_path)
        if p.is_absolute():
            return p
        return self.base_dir / object_path

    async def put(
        self, object_path: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        dest = self._resolve(object_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return str(dest)

    async def get(self, object_path: str) -> bytes:
        p = self._resolve(object_path)
        if not p.is_file():
            raise FileNotFoundError(f"Missing local object: {object_path}")
        return p.read_bytes()

    async def delete(self, object_path: str) -> None:
        p = self._resolve(object_path)
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass

    async def exists(self, object_path: str) -> bool:
        return self._resolve(object_path).is_file()


class SupabaseStorageBackend(FileStorageBackend):
    """Private Supabase Storage backend using service-role key (backend-only)."""

    def __init__(self, supabase_url: str, secret_key: str, bucket: str) -> None:
        self.base_url = supabase_url.rstrip("/")
        self.secret_key = secret_key
        self.bucket = bucket

    def _headers(self, extra: Optional[dict] = None) -> dict:
        h = {
            "Authorization": f"Bearer {self.secret_key}",
            "apikey": self.secret_key,
        }
        if extra:
            h.update(extra)
        return h

    async def _request_with_retry(
        self, method: str, url: str, **kwargs
    ) -> httpx.Response:
        last_exc: Optional[Exception] = None
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    resp = await client.request(method, url, **kwargs)
                    if resp.status_code >= 500 and attempt < 2:
                        await asyncio.sleep(0.4 * (attempt + 1))
                        continue
                    return resp
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < 2:
                    await asyncio.sleep(0.4 * (attempt + 1))
        raise RuntimeError(f"Supabase storage request failed after retries: {last_exc}")

    async def put(
        self, object_path: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        clean_path = object_path.lstrip("/")
        url = f"{self.base_url}/storage/v1/object/{self.bucket}/{clean_path}"
        resp = await self._request_with_retry(
            "POST",
            url,
            headers=self._headers({"Content-Type": content_type, "x-upsert": "true"}),
            content=data,
        )
        resp.raise_for_status()
        return clean_path

    async def get(self, object_path: str) -> bytes:
        clean_path = object_path.lstrip("/")
        url = f"{self.base_url}/storage/v1/object/{self.bucket}/{clean_path}"
        buf = bytearray()
        for attempt in range(3):
            try:
                buf.clear()
                async with httpx.AsyncClient(timeout=60.0) as client:
                    async with client.stream("GET", url, headers=self._headers()) as resp:
                        if resp.status_code == 404:
                            raise FileNotFoundError(f"Object not found: {clean_path}")
                        resp.raise_for_status()
                        async for chunk in resp.aiter_bytes(chunk_size=65536):
                            buf.extend(chunk)
                return bytes(buf)
            except FileNotFoundError:
                raise
            except httpx.HTTPError as exc:
                if attempt == 2:
                    raise RuntimeError(f"Failed downloading {clean_path}: {exc}") from exc
                await asyncio.sleep(0.4 * (attempt + 1))
        return bytes(buf)

    async def delete(self, object_path: str) -> None:
        clean_path = object_path.lstrip("/")
        url = f"{self.base_url}/storage/v1/object/{self.bucket}"
        resp = await self._request_with_retry(
            "DELETE",
            url,
            headers=self._headers({"Content-Type": "application/json"}),
            json={"prefixes": [clean_path]},
        )
        if resp.status_code >= 400 and resp.status_code != 404:
            logger.warning("Failed deleting Supabase object %s: %s", clean_path, resp.text)

    async def exists(self, object_path: str) -> bool:
        clean_path = object_path.lstrip("/")
        url = f"{self.base_url}/storage/v1/object/info/{self.bucket}/{clean_path}"
        resp = await self._request_with_retry("GET", url, headers=self._headers())
        return resp.status_code == 200

    async def create_signed_url(self, object_path: str, expires_in: int = 60) -> Optional[str]:
        clean_path = object_path.lstrip("/")
        url = f"{self.base_url}/storage/v1/object/sign/{self.bucket}/{clean_path}"
        resp = await self._request_with_retry(
            "POST",
            url,
            headers=self._headers({"Content-Type": "application/json"}),
            json={"expiresIn": expires_in},
        )
        resp.raise_for_status()
        signed_path = resp.json().get("signedURL", "")
        if signed_path.startswith("http"):
            return signed_path
        return f"{self.base_url}/storage/v1{signed_path}"


def get_knowledge_storage() -> FileStorageBackend:
    settings = get_settings()
    mode = settings.effective_storage_backend
    if mode == "supabase":
        if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
            raise RuntimeError("SUPABASE_URL and SUPABASE_SECRET_KEY are required for supabase storage.")
        return SupabaseStorageBackend(
            supabase_url=settings.SUPABASE_URL,
            secret_key=settings.SUPABASE_SECRET_KEY,
            bucket=settings.SUPABASE_KNOWLEDGE_BUCKET,
        )
    return LocalFileStorageBackend(settings.upload_path)


def get_media_storage() -> FileStorageBackend:
    settings = get_settings()
    mode = settings.effective_storage_backend
    if mode == "supabase":
        if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
            raise RuntimeError("SUPABASE_URL and SUPABASE_SECRET_KEY are required for supabase storage.")
        return SupabaseStorageBackend(
            supabase_url=settings.SUPABASE_URL,
            secret_key=settings.SUPABASE_SECRET_KEY,
            bucket=settings.SUPABASE_MEDIA_BUCKET,
        )
    return LocalFileStorageBackend(settings.upload_path / "media-library")
