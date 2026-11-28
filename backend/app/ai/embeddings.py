import asyncio
from collections import OrderedDict
from dataclasses import dataclass, field
import logging
import math
import random
import re
import time
from typing import List, Optional, Tuple

from google.genai import types

from app.ai.cache import get_cached_query_embedding, set_cached_query_embedding
from app.ai.gemini_client import _offline_embedding, gemini_client
from app.core.config import get_settings

logger = logging.getLogger("aicms.embeddings")
settings = get_settings()

MAX_EMBED_BATCH_SIZE = 100


@dataclass
class EmbeddingStats:
    batches: int = 0
    retries: int = 0
    rate_limit_429s: int = 0
    per_batch_ms: List[float] = field(default_factory=list)


class TokenBucketLimiter:
    """Shared async token-bucket rate limiter to avoid 429 storms during concurrent embedding."""

    def __init__(self, rate_per_sec: float = 5.0, capacity: float = 10.0) -> None:
        self.rate_per_sec = rate_per_sec
        self.capacity = capacity
        self._tokens = capacity
        self._last = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self, tokens: float = 1.0) -> None:
        while True:
            async with self._lock:
                now = time.monotonic()
                elapsed = now - self._last
                self._tokens = min(self.capacity, self._tokens + elapsed * self.rate_per_sec)
                self._last = now
                if self._tokens >= tokens:
                    self._tokens -= tokens
                    return
                wait_for = (tokens - self._tokens) / self.rate_per_sec
            await asyncio.sleep(min(wait_for, 1.0))


_embed_limiter = TokenBucketLimiter(rate_per_sec=5.0, capacity=10.0)
_chunk_emb_cache: OrderedDict[str, List[float]] = OrderedDict()
_CHUNK_CACHE_MAX = 2048


def get_cached_chunk_embedding(content_hash: str, expected_dim: int) -> Optional[List[float]]:
    key = f"{expected_dim}:{content_hash}"
    vec = _chunk_emb_cache.get(key)
    if vec is not None:
        _chunk_emb_cache.move_to_end(key)
    return vec


def set_cached_chunk_embedding(content_hash: str, vec: List[float]) -> None:
    if not content_hash or not vec:
        return
    key = f"{len(vec)}:{content_hash}"
    _chunk_emb_cache[key] = vec
    _chunk_emb_cache.move_to_end(key)
    if len(_chunk_emb_cache) > _CHUNK_CACHE_MAX:
        _chunk_emb_cache.popitem(last=False)


def normalize_vector(vec: List[float]) -> List[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [v / norm for v in vec]


def _extract_retry_after(exc: Exception) -> Optional[float]:
    resp = getattr(exc, "response", None)
    if resp is not None:
        headers = getattr(resp, "headers", None) or {}
        ra = headers.get("retry-after") or headers.get("Retry-After")
        if ra:
            try:
                return float(ra)
            except ValueError:
                pass
    m = re.search(r"retry[- ]after[:\s]+(\d+(?:\.\d+)?)", str(exc), re.IGNORECASE)
    if m:
        return float(m.group(1))
    return None


async def _embed_single_batch(
    batch: List[str],
    task: str,
    sem: asyncio.Semaphore,
    stats: EmbeddingStats,
    limiter: Optional[TokenBucketLimiter] = None,
) -> List[List[float]]:
    lim = limiter or _embed_limiter
    async with sem:
        t0 = time.perf_counter()
        for attempt in range(4):
            await lim.acquire(1.0)
            try:
                resp = await gemini_client._client.aio.models.embed_content(
                    model=settings.EMBEDDING_MODEL,
                    contents=batch,
                    config=types.EmbedContentConfig(
                        task_type=task,
                        output_dimensionality=settings.EMBEDDING_DIM,
                    ),
                )
                stats.per_batch_ms.append(round((time.perf_counter() - t0) * 1000.0, 2))
                return [normalize_vector(list(e.values)) for e in resp.embeddings]
            except Exception as exc:
                msg = str(exc).lower()
                is_429 = "429" in msg or "resource_exhausted" in msg or "rate" in msg
                if is_429:
                    stats.rate_limit_429s += 1
                if attempt < 3:
                    stats.retries += 1
                    retry_after = _extract_retry_after(exc)
                    backoff = retry_after if retry_after is not None else (0.5 * (2**attempt) + random.uniform(0.0, 0.3))
                    logger.warning(
                        "Embedding batch attempt %d failed (%s, 429=%s), retrying in %.2fs: %s",
                        attempt + 1,
                        task,
                        is_429,
                        backoff,
                        exc,
                    )
                    await asyncio.sleep(min(backoff, 15.0))
        stats.per_batch_ms.append(round((time.perf_counter() - t0) * 1000.0, 2))
        return [_offline_embedding(t, dim=128) for t in batch]


async def embed_texts_with_stats(
    texts: List[str],
    task: str = "RETRIEVAL_DOCUMENT",
    batch_size: int = MAX_EMBED_BATCH_SIZE,
    max_concurrency: int = 5,
    limiter: Optional[TokenBucketLimiter] = None,
) -> Tuple[List[List[float]], EmbeddingStats]:
    """Generate normalized embeddings concurrently with token-bucket rate limiting and stats."""
    stats = EmbeddingStats()
    if not texts:
        return [], stats

    clipped = [t[:4000] if t else " " for t in texts]
    eff_batch = min(batch_size, MAX_EMBED_BATCH_SIZE)

    if gemini_client._client is not None:
        batches = [clipped[i : i + eff_batch] for i in range(0, len(clipped), eff_batch)]
        stats.batches = len(batches)
        sem = asyncio.Semaphore(max_concurrency)
        batch_results = await asyncio.gather(
            *[_embed_single_batch(b, task, sem, stats, limiter=limiter) for b in batches]
        )
        results: List[List[float]] = []
        for b_vecs in batch_results:
            results.extend(b_vecs)
        return results, stats

    stats.batches = 1
    t0 = time.perf_counter()
    vecs = [_offline_embedding(t, dim=128) for t in clipped]
    stats.per_batch_ms.append(round((time.perf_counter() - t0) * 1000.0, 2))
    return vecs, stats


async def embed_texts(
    texts: List[str],
    task: str = "RETRIEVAL_DOCUMENT",
    batch_size: int = MAX_EMBED_BATCH_SIZE,
    max_concurrency: int = 5,
) -> List[List[float]]:
    vecs, _ = await embed_texts_with_stats(
        texts,
        task=task,
        batch_size=batch_size,
        max_concurrency=max_concurrency,
    )
    return vecs


async def embed_query(text: str) -> List[float]:
    model = settings.EMBEDDING_MODEL if gemini_client._client is not None else "offline-128"
    dim = settings.EMBEDDING_DIM if gemini_client._client is not None else 128
    cached = get_cached_query_embedding(text, model=model, dim=dim)
    if cached is not None:
        return cached
    vecs = await embed_texts([text], task="RETRIEVAL_QUERY")
    vec = vecs[0] if vecs else []
    if vec:
        set_cached_query_embedding(text, model=model, dim=dim, vec=vec)
    return vec
