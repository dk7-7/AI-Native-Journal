"""In-memory LRU and TTL caches for RAG query embeddings, intent routing, and public answers."""

import hashlib
import time
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple


def normalize_query_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


def hash_normalized_text(text: str) -> str:
    norm = normalize_query_text(text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


class _LRUCache:
    def __init__(self, maxsize: int = 512) -> None:
        self._maxsize = maxsize
        self._data: OrderedDict[str, Any] = OrderedDict()

    def get(self, key: str) -> Optional[Any]:
        if key not in self._data:
            return None
        self._data.move_to_end(key)
        return self._data[key]

    def set(self, key: str, value: Any) -> None:
        if key in self._data:
            self._data.move_to_end(key)
        self._data[key] = value
        if len(self._data) > self._maxsize:
            self._data.popitem(last=False)

    def clear(self) -> None:
        self._data.clear()


class _TTLCache:
    def __init__(self, maxsize: int = 256, ttl_seconds: float = 120.0) -> None:
        self._maxsize = maxsize
        self._ttl = ttl_seconds
        self._data: OrderedDict[Tuple[Any, ...], Tuple[float, Any]] = OrderedDict()

    def get(self, key: Tuple[Any, ...]) -> Optional[Any]:
        item = self._data.get(key)
        if item is None:
            return None
        ts, val = item
        if time.monotonic() - ts > self._ttl:
            self._data.pop(key, None)
            return None
        self._data.move_to_end(key)
        return val

    def set(self, key: Tuple[Any, ...], value: Any) -> None:
        if key in self._data:
            self._data.move_to_end(key)
        self._data[key] = (time.monotonic(), value)
        if len(self._data) > self._maxsize:
            self._data.popitem(last=False)

    def clear(self) -> None:
        self._data.clear()


_query_embedding_cache = _LRUCache(maxsize=512)
_intent_cache = _LRUCache(maxsize=512)
_public_answer_cache = _TTLCache(maxsize=256, ttl_seconds=120.0)
_corpus_version: int = 1


def get_corpus_version() -> int:
    return _corpus_version


def bump_corpus_version() -> int:
    global _corpus_version
    _corpus_version += 1
    _public_answer_cache.clear()
    return _corpus_version


def get_cached_query_embedding(text: str, model: str, dim: int) -> Optional[List[float]]:
    key = f"{model}:{dim}:{hash_normalized_text(text)}"
    return _query_embedding_cache.get(key)


def set_cached_query_embedding(text: str, model: str, dim: int, vec: List[float]) -> None:
    key = f"{model}:{dim}:{hash_normalized_text(text)}"
    _query_embedding_cache.set(key, vec)


def get_cached_intent(message: str) -> Optional[str]:
    return _intent_cache.get(hash_normalized_text(message))


def set_cached_intent(message: str, intent: str) -> None:
    _intent_cache.set(hash_normalized_text(message), intent)


def get_cached_public_answer(question: str, scope: str) -> Optional[Any]:
    key = (hash_normalized_text(question), scope, _corpus_version)
    return _public_answer_cache.get(key)


def set_cached_public_answer(question: str, scope: str, response: Any) -> None:
    key = (hash_normalized_text(question), scope, _corpus_version)
    _public_answer_cache.set(key, response)


def clear_all_rag_caches() -> None:
    _query_embedding_cache.clear()
    _intent_cache.clear()
    _public_answer_cache.clear()
