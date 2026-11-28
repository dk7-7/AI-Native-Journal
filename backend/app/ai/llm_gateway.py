"""Centralized Gemini llm_call() gateway with model tiering, circuit breaker, retries, and usage/budget tracking."""

import asyncio
import logging
import random
import re
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.db.models.llm_usage import LLMUsage
from app.db.models.user import User, UserRole
from app.db.session import async_session_factory

logger = logging.getLogger("aicms.ai.gateway")

# Approximate per-1M token pricing (USD) for cost estimation
MODEL_PRICING_PER_1M: Dict[str, Tuple[float, float]] = {
    "gemini-flash-lite-latest": (0.075, 0.30),
    "gemini-3.1-flash-lite": (0.10, 0.40),
    "gemini-3.1-flash-lite-preview": (0.10, 0.40),
    "gemini-flash-latest": (0.15, 0.60),
    "gemini-2.5-flash-lite": (0.075, 0.30),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-embedding-001": (0.02, 0.0),
}


@dataclass(frozen=True)
class FeatureTierConfig:
    tier: str  # "lite" | "standard"
    temperature: float
    max_output_tokens: int
    thinking_budget: int  # 0 = off/minimal


FEATURE_CONFIGS: Dict[str, FeatureTierConfig] = {
    "intent": FeatureTierConfig("lite", 0.0, 128, 0),
    "rewrite": FeatureTierConfig("lite", 0.1, 160, 0),
    "rerank": FeatureTierConfig("lite", 0.0, 200, 0),
    "tags": FeatureTierConfig("lite", 0.2, 160, 0),
    "category": FeatureTierConfig("lite", 0.0, 64, 0),
    "product_help": FeatureTierConfig("lite", 0.2, 400, 0),
    "summary": FeatureTierConfig("lite", 0.2, 300, 0),
    "rag_answer": FeatureTierConfig("standard", 0.2, 700, 512),
    "draft": FeatureTierConfig("standard", 0.5, 1600, 512),
    "media_analysis": FeatureTierConfig("standard", 0.2, 450, 0),
    "ocr": FeatureTierConfig("standard", 0.0, 1200, 0),
    "translate": FeatureTierConfig("lite", 0.2, 500, 0),
    "coordinator": FeatureTierConfig("lite", 0.1, 300, 0),
    "embedding": FeatureTierConfig("lite", 0.0, 0, 0),
}


class BudgetExceededError(AppError):
    def __init__(
        self,
        message: str = "You've reached today's AI limit. It resets at midnight.",
    ):
        super().__init__(message=message, code="AI_BUDGET_EXCEEDED", status_code=429)


class FeatureDisabledError(AppError):
    def __init__(self, feature: str):
        super().__init__(
            message=f"AI feature '{feature}' is currently disabled by an administrator.",
            code="AI_FEATURE_DISABLED",
            status_code=503,
        )


class ModelCircuitBreaker:
    """Per-model circuit breaker: 2 failures within 30s -> open for 60s."""

    def __init__(
        self,
        failure_threshold: int = 2,
        window_seconds: float = 30.0,
        cooldown_seconds: float = 60.0,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.window_seconds = window_seconds
        self.cooldown_seconds = cooldown_seconds
        self._failures: Dict[str, List[float]] = {}
        self._open_until: Dict[str, float] = {}

    def is_open(self, model: str) -> bool:
        until = self._open_until.get(model, 0.0)
        if until <= 0.0:
            return False
        if time.monotonic() >= until:
            self._open_until.pop(model, None)
            self._failures.pop(model, None)
            return False
        return True

    def record_failure(self, model: str) -> None:
        now = time.monotonic()
        recent = [t for t in self._failures.get(model, []) if now - t <= self.window_seconds]
        recent.append(now)
        self._failures[model] = recent
        if len(recent) >= self.failure_threshold:
            self._open_until[model] = now + self.cooldown_seconds
            logger.warning("Circuit breaker OPEN for model %s for %ss", model, self.cooldown_seconds)

    def record_success(self, model: str) -> None:
        self._failures.pop(model, None)
        self._open_until.pop(model, None)

    def reset(self) -> None:
        self._failures.clear()
        self._open_until.clear()


circuit_breaker = ModelCircuitBreaker()


def estimate_cost_usd(
    model: str, input_tokens: int, output_tokens: int, cached_tokens: int = 0
) -> float:
    in_rate, out_rate = MODEL_PRICING_PER_1M.get(model, (0.10, 0.40))
    billable_in = max(0, input_tokens - cached_tokens) + int(cached_tokens * 0.25)
    return round((billable_in * in_rate + output_tokens * out_rate) / 1_000_000.0, 6)


def is_retryable_exception(exc: Exception) -> bool:
    """Retry only on 429, 500, 503, UNAVAILABLE, RESOURCE_EXHAUSTED, or timeouts. Never on validation/safety."""
    if isinstance(exc, (ValueError, TypeError, asyncio.TimeoutError)):
        return isinstance(exc, asyncio.TimeoutError)
    msg = str(exc).lower()
    if any(k in msg for k in ("400", "422", "invalid_argument", "safety", "blocked", "validation")):
        return False
    return any(
        k in msg
        for k in ("429", "500", "503", "unavailable", "resource_exhausted", "timeout", "deadline")
    )


def _extract_retry_after(exc: Exception) -> Optional[float]:
    m = re.search(r"retry[- ]after[:\s]+(\d+(?:\.\d+)?)", str(exc), re.IGNORECASE)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            pass
    return None


def get_model_chain(feature: str) -> List[str]:
    s = get_settings()
    cfg = FEATURE_CONFIGS.get(feature, FEATURE_CONFIGS["rag_answer"])
    if cfg.tier == "lite":
        raw = [s.GEMINI_LITE_MODEL, s.GEMINI_MODEL, s.GEMINI_FALLBACK_MODEL]
    else:
        raw = [s.GEMINI_MODEL, s.GEMINI_FALLBACK_MODEL, s.GEMINI_LITE_MODEL]
    out: List[str] = []
    for m in raw:
        if m and m not in out:
            out.append(m)
    return out


def get_daily_token_limit(role: Optional[UserRole]) -> int:
    s = get_settings()
    if role == UserRole.ADMIN:
        return s.AI_DAILY_TOKENS_ADMIN
    if role == UserRole.EDITOR:
        return s.AI_DAILY_TOKENS_EDITOR
    return s.AI_DAILY_TOKENS_USER


async def get_user_daily_usage(db: AsyncSession, user_id: str) -> int:
    start_of_day = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    res = await db.execute(
        select(
            func.coalesce(
                func.sum(LLMUsage.input_tokens + LLMUsage.output_tokens + LLMUsage.thinking_tokens),
                0,
            )
        ).where(LLMUsage.user_id == user_id, LLMUsage.created_at >= start_of_day)
    )
    return int(res.scalar_one() or 0)


async def check_budget_and_kill_switch(
    db: Optional[AsyncSession], feature: str, user: Optional[User]
) -> None:
    s = get_settings()
    disabled = {
        f.strip().lower() for f in (s.AI_DISABLED_FEATURES or "").split(",") if f.strip()
    }
    if feature.lower() in disabled or "all" in disabled:
        raise FeatureDisabledError(feature)

    if db is not None and user is not None and user.role != UserRole.ADMIN:
        used = await get_user_daily_usage(db, user.id)
        limit = get_daily_token_limit(user.role)
        if used >= limit:
            raise BudgetExceededError()


async def persist_llm_usage(
    db: Optional[AsyncSession],
    *,
    feature: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    thinking_tokens: int = 0,
    cached_tokens: int = 0,
    latency_ms: int = 0,
    status: str = "ok",
    user_id: Optional[str] = None,
    trace_id: Optional[str] = None,
    agent_run_id: Optional[str] = None,
) -> None:
    cost = estimate_cost_usd(model, input_tokens, output_tokens, cached_tokens)
    row = LLMUsage(
        id=str(uuid.uuid4()),
        feature=feature,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        thinking_tokens=thinking_tokens,
        cached_tokens=cached_tokens,
        estimated_cost_usd=cost,
        latency_ms=latency_ms,
        status=status,
        user_id=user_id,
        trace_id=trace_id,
        agent_run_id=agent_run_id,
    )
    try:
        if db is not None:
            db.add(row)
            await db.commit()
        else:
            async with async_session_factory() as session:
                session.add(row)
                await session.commit()
    except Exception as exc:
        logger.debug("Skipping llm_usage insert: %s", exc)


async def llm_call(
    feature: str,
    contents: Any,
    *,
    config: Optional[Dict[str, Any]] = None,
    db: Optional[AsyncSession] = None,
    user: Optional[User] = None,
    trace_id: Optional[str] = None,
    agent_run_id: Optional[str] = None,
    timeout_seconds: float = 20.0,
) -> Tuple[Any, str, Dict[str, int]]:
    """Unified Gemini call wrapper with model tiering, circuit breaker, retries, and usage logging."""
    from app.ai.gemini_client import gemini_client

    await check_budget_and_kill_switch(db, feature, user)

    if gemini_client._client is None:
        raise RuntimeError("Gemini client not configured (offline mode).")

    feat_cfg = FEATURE_CONFIGS.get(feature, FEATURE_CONFIGS["rag_answer"])
    chain = get_model_chain(feature)
    active_chain = [m for m in chain if not circuit_breaker.is_open(m)] or chain[-1:]

    if config is None or isinstance(config, dict):
        call_cfg: Any = dict(config or {})
        call_cfg.setdefault("temperature", feat_cfg.temperature)
        call_cfg.setdefault("max_output_tokens", feat_cfg.max_output_tokens)
    else:
        call_cfg = config

    t_start = time.perf_counter()
    last_exc: Optional[Exception] = None
    status_label = "ok"

    for model_idx, model_name in enumerate(active_chain):
        if model_idx > 0:
            status_label = "fallback"
        for attempt in range(3):  # initial + up to 2 retries per model
            elapsed = time.perf_counter() - t_start
            remaining = timeout_seconds - elapsed
            if remaining <= 0.5:
                break
            attempt_timeout = min(remaining, 9.0)
            try:
                resp = await asyncio.wait_for(
                    gemini_client._client.aio.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=call_cfg,
                    ),
                    timeout=attempt_timeout,
                )
                circuit_breaker.record_success(model_name)
                usage_meta = getattr(resp, "usage_metadata", None)
                in_tok = int(getattr(usage_meta, "prompt_token_count", 0) or 0)
                out_tok = int(getattr(usage_meta, "candidates_token_count", 0) or 0)
                think_tok = int(getattr(usage_meta, "thoughts_token_count", 0) or 0)
                cached_tok = int(getattr(usage_meta, "cached_content_token_count", 0) or 0)
                latency_ms = int((time.perf_counter() - t_start) * 1000)

                await persist_llm_usage(
                    db,
                    feature=feature,
                    model=model_name,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    thinking_tokens=think_tok,
                    cached_tokens=cached_tok,
                    latency_ms=latency_ms,
                    status=status_label,
                    user_id=user.id if user else None,
                    trace_id=trace_id,
                    agent_run_id=agent_run_id,
                )
                return resp, model_name, {
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "thinking_tokens": think_tok,
                    "cached_tokens": cached_tok,
                    "latency_ms": latency_ms,
                }
            except Exception as exc:
                last_exc = exc
                if "404" in str(exc) or "not_found" in str(exc).lower():
                    circuit_breaker.record_failure(model_name)
                    status_label = "fallback"
                    break
                if not is_retryable_exception(exc):
                    await persist_llm_usage(
                        db,
                        feature=feature,
                        model=model_name,
                        input_tokens=0,
                        output_tokens=0,
                        latency_ms=int((time.perf_counter() - t_start) * 1000),
                        status="error",
                        user_id=user.id if user else None,
                        trace_id=trace_id,
                        agent_run_id=agent_run_id,
                    )
                    raise
                circuit_breaker.record_failure(model_name)
                status_label = "retry"
                if attempt < 2:
                    ra = _extract_retry_after(exc)
                    backoff = ra if ra is not None else (0.4 * (2**attempt) + random.uniform(0.0, 0.2))
                    if time.perf_counter() - t_start + backoff < timeout_seconds:
                        await asyncio.sleep(backoff)
                    else:
                        break

    await persist_llm_usage(
        db,
        feature=feature,
        model=active_chain[-1],
        input_tokens=0,
        output_tokens=0,
        latency_ms=int((time.perf_counter() - t_start) * 1000),
        status="error",
        user_id=user.id if user else None,
        trace_id=trace_id,
        agent_run_id=agent_run_id,
    )
    raise last_exc or RuntimeError("All Gemini models failed or timed out.")
