"""Optional Langfuse observability instrumentation with secret scrubbing and trace scoring."""

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger("aicms.ai.observability")

_SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|AIza[A-Za-z0-9_-]{20,}|sb_secret_[A-Za-z0-9_-]+|Bearer\s+[A-Za-z0-9._-]+)",
    re.IGNORECASE,
)


def scrub_text(val: Optional[str], max_len: int = 500) -> str:
    if not val:
        return ""
    cleaned = _SECRET_RE.sub("[REDACTED]", val)
    return cleaned[:max_len]


def scrub_payload(obj: Any, *, allow_private_text: bool = False) -> Any:
    if isinstance(obj, str):
        return scrub_text(obj)
    if isinstance(obj, dict):
        out: Dict[str, Any] = {}
        for k, v in list(obj.items())[:25]:
            k_str = str(k)
            if any(s in k_str.lower() for s in ("secret", "password", "token", "key", "auth")):
                out[k_str] = "[REDACTED]"
            elif not allow_private_text and k_str.lower() in ("text", "ocr_text", "body_html", "snippet"):
                out[k_str] = "[PRIVATE_TEXT_REDACTED]"
            else:
                out[k_str] = scrub_payload(v, allow_private_text=allow_private_text)
        return out
    if isinstance(obj, list):
        return [scrub_payload(x, allow_private_text=allow_private_text) for x in obj[:20]]
    return obj


def is_langfuse_enabled() -> bool:
    s = get_settings()
    return (
        (s.OBSERVABILITY_BACKEND or "none").strip().lower() == "langfuse"
        and bool(s.LANGFUSE_PUBLIC_KEY and s.LANGFUSE_SECRET_KEY)
    )


def get_trace_url(trace_id: str) -> Optional[str]:
    if not trace_id:
        return None
    s = get_settings()
    if (s.OBSERVABILITY_BACKEND or "none").strip().lower() != "langfuse":
        return None
    return f"{s.LANGFUSE_HOST.rstrip('/')}/trace/{trace_id}"


async def _send_langfuse_batch(events: List[Dict[str, Any]]) -> None:
    if not is_langfuse_enabled() or not events:
        return
    s = get_settings()
    url = f"{s.LANGFUSE_HOST.rstrip('/')}/api/public/ingestion"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(
                url,
                auth=(s.LANGFUSE_PUBLIC_KEY, s.LANGFUSE_SECRET_KEY),
                json={"batch": events},
            )
    except Exception as exc:
        logger.debug("Langfuse ingestion skipped: %s", exc)


async def record_llm_trace(
    trace_id: str,
    *,
    user_role: str,
    agent_name: str,
    model: str,
    latency_ms: int,
    token_usage: Optional[Dict[str, Any]] = None,
    tool_calls: Optional[List[str]] = None,
    chunk_ids: Optional[List[str]] = None,
    error: Optional[str] = None,
    input_summary: Optional[str] = None,
    output_summary: Optional[str] = None,
) -> None:
    s = get_settings()
    allow_priv = bool(s.LANGFUSE_LOG_PRIVATE_DOCS)
    meta = scrub_payload(
        {
            "user_role": user_role,
            "agent_name": agent_name,
            "model": model,
            "latency_ms": latency_ms,
            "token_usage": token_usage or {},
            "tool_calls": tool_calls or [],
            "chunk_ids": chunk_ids or [],
            "error": error,
        },
        allow_private_text=allow_priv,
    )
    logger.info("llm_trace trace_id=%s agent=%s latency_ms=%d", trace_id, agent_name, latency_ms)
    if not is_langfuse_enabled():
        return
    now = datetime.now(timezone.utc).isoformat()
    events = [
        {
            "id": str(uuid.uuid4()),
            "type": "trace-create",
            "timestamp": now,
            "body": {
                "id": trace_id,
                "name": agent_name,
                "input": scrub_text(input_summary),
                "output": scrub_text(output_summary),
                "metadata": meta,
            },
        }
    ]
    await _send_langfuse_batch(events)


async def record_trace_score(
    trace_id: str,
    *,
    name: str,
    value: float,
    comment: str = "",
) -> None:
    if not is_langfuse_enabled() or not trace_id:
        return
    now = datetime.now(timezone.utc).isoformat()
    await _send_langfuse_batch(
        [
            {
                "id": str(uuid.uuid4()),
                "type": "score-create",
                "timestamp": now,
                "body": {
                    "id": str(uuid.uuid4()),
                    "traceId": trace_id,
                    "name": name,
                    "value": float(value),
                    "comment": scrub_text(comment, 200),
                },
            }
        ]
    )
