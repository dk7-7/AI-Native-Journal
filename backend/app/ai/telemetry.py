"""Structured per-stage timing instrumentation for RAG requests."""

import json
import logging
import time
from contextlib import contextmanager
from typing import Any, Dict, Iterator, Optional

logger = logging.getLogger("aicms.rag.telemetry")

RAG_STAGES = (
    "intent_routing",
    "query_rewrite",
    "query_embedding",
    "retrieval",
    "rerank",
    "llm_ttft",
    "llm_total",
    "post_processing",
)


class RagTimer:
    """Tracks per-stage millisecond durations for a single RAG request."""

    def __init__(self, trace_id: str, surface: str) -> None:
        self.trace_id = trace_id
        self.surface = surface
        self._start = time.perf_counter()
        self.stages: Dict[str, float] = {stage: 0.0 for stage in RAG_STAGES}

    @contextmanager
    def stage(self, name: str) -> Iterator[None]:
        t0 = time.perf_counter()
        try:
            yield
        finally:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.stages[name] = round(self.stages.get(name, 0.0) + elapsed_ms, 2)

    def set_stage_ms(self, name: str, ms: float) -> None:
        self.stages[name] = round(ms, 2)

    def to_dict(self) -> Dict[str, float]:
        total_ms = round((time.perf_counter() - self._start) * 1000.0, 2)
        out = dict(self.stages)
        out["total"] = total_ms
        return out


def log_rag_timings(
    timer: RagTimer,
    *,
    model: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, float]:
    timings = timer.to_dict()
    payload: Dict[str, Any] = {
        "event": "rag_timings",
        "trace_id": timer.trace_id,
        "surface": timer.surface,
        "timings_ms": timings,
    }
    if model:
        payload["model"] = model
    if extra:
        payload.update(extra)
    logger.info(json.dumps(payload, default=str))
    return timings
