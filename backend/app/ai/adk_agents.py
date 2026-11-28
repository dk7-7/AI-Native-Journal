import asyncio
import json
import logging
import os
import time
from typing import AsyncIterator, Dict, List, Optional, Tuple, Type, TypeVar

from google import genai
from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings

logger = logging.getLogger("aicms.adk")
settings = get_settings()

APP_NAME = "ai_native_cms"

PRIMARY_TIMEOUT_SEC = 5.5
FALLBACK_TIMEOUT_SEC = 8.0
TOTAL_BUDGET_SEC = 20.0
HEDGE_DELAY_SEC = 3.0
CIRCUIT_FAIL_THRESHOLD = 2
CIRCUIT_COOLDOWN_SEC = 60.0


def get_api_key() -> str:
    return settings.GOOGLE_API_KEY.strip()


def has_adk_credentials() -> bool:
    key = get_api_key()
    return bool(key and not key.startswith("mock"))


def _ensure_adk_env() -> None:
    key = get_api_key()
    if key and not key.startswith("mock"):
        os.environ["GOOGLE_API_KEY"] = key


def default_model_chain(primary: Optional[str] = None) -> List[str]:
    models: List[str] = []
    for m in [
        primary or settings.GEMINI_MODEL,
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
        "gemini-3.8-flash",
    ]:
        if m and m not in models:
            models.append(m)
    return models


class ModelCircuitBreaker:
    """Skips a model for `cooldown_sec` after `threshold` consecutive failures."""

    def __init__(
        self,
        threshold: int = CIRCUIT_FAIL_THRESHOLD,
        cooldown_sec: float = CIRCUIT_COOLDOWN_SEC,
    ) -> None:
        self.threshold = threshold
        self.cooldown_sec = cooldown_sec
        self._failures: Dict[str, int] = {}
        self._open_until: Dict[str, float] = {}

    def is_open(self, model_name: str) -> bool:
        until = self._open_until.get(model_name)
        if until is None:
            return False
        if time.monotonic() >= until:
            self._open_until.pop(model_name, None)
            self._failures[model_name] = 0
            return False
        return True

    def record_success(self, model_name: str) -> None:
        self._failures[model_name] = 0
        self._open_until.pop(model_name, None)

    def record_failure(self, model_name: str) -> None:
        count = self._failures.get(model_name, 0) + 1
        self._failures[model_name] = count
        if count >= self.threshold:
            self._open_until[model_name] = time.monotonic() + self.cooldown_sec
            logger.warning(
                "Circuit breaker opened for model %s for %.0fs",
                model_name,
                self.cooldown_sec,
            )

    def reset(self) -> None:
        self._failures.clear()
        self._open_until.clear()


circuit_breaker = ModelCircuitBreaker()

_RUNNER_CACHE: Dict[Tuple[str, str, str, float, int], Tuple[LlmAgent, InMemoryRunner]] = {}
_GENAI_CLIENT: Optional[genai.Client] = None


def _get_genai_client() -> genai.Client:
    global _GENAI_CLIENT
    if _GENAI_CLIENT is None:
        _GENAI_CLIENT = genai.Client(api_key=get_api_key())
    return _GENAI_CLIENT


def _get_or_create_runner(
    *,
    name: str,
    model_name: str,
    instruction: str,
    output_schema: Optional[Type[BaseModel]],
    temperature: float,
    max_output_tokens: int,
) -> InMemoryRunner:
    schema_key = output_schema.__name__ if output_schema else "text"
    key = (name, model_name, schema_key, round(temperature, 2), max_output_tokens)
    cached = _RUNNER_CACHE.get(key)
    if cached is not None:
        return cached[1]

    gen_config = types.GenerateContentConfig(
        temperature=temperature,
        max_output_tokens=max_output_tokens,
    )
    if "3.5-flash-lite" not in model_name:
        gen_config.thinking_config = types.ThinkingConfig(thinking_budget=0)

    agent = LlmAgent(
        name=name,
        model=model_name,
        instruction=instruction,
        output_schema=output_schema,
        generate_content_config=gen_config,
    )
    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
    _RUNNER_CACHE[key] = (agent, runner)
    return runner


async def run_adk_agent(
    *,
    name: str,
    instruction: str,
    prompt: str,
    output_schema: Optional[Type[BaseModel]] = None,
    models: Optional[List[str]] = None,
    temperature: float = 0.2,
    max_output_tokens: int = 1024,
    timeout: Optional[float] = None,
    use_direct_for_structured: bool = True,
    feature: str = "coordinator",
    db: Optional[object] = None,
    user: Optional[object] = None,
    trace_id: Optional[str] = None,
    agent_run_id: Optional[str] = None,
    conversation_id: Optional[str] = None,
) -> Tuple[str, str]:
    """Execute LLM generation with circuit-broken model fallback and total budget.

    Uses direct google-genai response_schema for single-shot structured calls when enabled,
    and reuses cached LlmAgent + InMemoryRunner instances for ADK calls.
    """
    from app.ai.llm_gateway import (
        BudgetExceededError,
        FeatureDisabledError,
        check_budget_and_kill_switch,
        get_model_chain,
        is_retryable_exception,
        persist_llm_usage,
    )

    if not has_adk_credentials():
        raise RuntimeError("GOOGLE_API_KEY is not configured for ADK")

    if use_direct_for_structured and output_schema is not None:
        return await run_genai_structured(
            name=name,
            instruction=instruction,
            prompt=prompt,
            output_schema=output_schema,
            models=models,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            timeout=timeout,
            feature=feature,
            db=db,
            user=user,
            trace_id=trace_id,
            agent_run_id=agent_run_id,
        )

    await check_budget_and_kill_switch(db, feature, user)  # type: ignore[arg-type]
    _ensure_adk_env()
    base_models = models or get_model_chain(feature)
    candidates = [m for m in base_models if not circuit_breaker.is_open(m)]
    if not candidates:
        candidates = list(base_models)[-1:]

    deadline = time.monotonic() + TOTAL_BUDGET_SEC
    last_exc: Optional[Exception] = None

    for idx, model_name in enumerate(candidates):
        remaining = deadline - time.monotonic()
        if remaining <= 0.2:
            break
        per_model_timeout = timeout or (
            PRIMARY_TIMEOUT_SEC if idx == 0 else FALLBACK_TIMEOUT_SEC
        )
        effective_timeout = min(per_model_timeout, remaining)
        t0 = time.perf_counter()

        try:
            runner = _get_or_create_runner(
                name=name,
                model_name=model_name,
                instruction=instruction,
                output_schema=output_schema,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )
            uid = getattr(user, "id", None) or "anon"
            adk_user_id = f"{uid}:{conversation_id or agent_run_id or 'default'}"
            session = await runner.session_service.create_session(
                app_name=APP_NAME,
                user_id=adk_user_id,
            )

            async def _collect() -> str:
                chunks: List[str] = []
                async for event in runner.run_async(
                    user_id=adk_user_id,
                    session_id=session.id,
                    new_message=types.Content(
                        role="user",
                        parts=[types.Part(text=prompt)],
                    ),
                ):
                    if event.content and event.content.parts:
                        for part in event.content.parts:
                            txt = getattr(part, "text", None)
                            if txt:
                                chunks.append(txt)
                return "".join(chunks).strip()

            text = await asyncio.wait_for(_collect(), timeout=effective_timeout)
            if text:
                circuit_breaker.record_success(model_name)
                await persist_llm_usage(
                    db,  # type: ignore[arg-type]
                    feature=feature,
                    model=model_name,
                    input_tokens=max(1, len(prompt) // 4),
                    output_tokens=max(1, len(text) // 4),
                    latency_ms=int((time.perf_counter() - t0) * 1000),
                    status="fallback" if idx > 0 else "ok",
                    user_id=getattr(user, "id", None),
                    trace_id=trace_id,
                    agent_run_id=agent_run_id,
                )
                logger.info("ADK agent %s answered with model=%s", name, model_name)
                return text, model_name
            raise RuntimeError(f"Empty response from {model_name}")
        except (BudgetExceededError, FeatureDisabledError):
            raise
        except Exception as exc:
            last_exc = exc
            if is_retryable_exception(exc):
                circuit_breaker.record_failure(model_name)
            logger.warning("ADK agent %s failed on %s: %s", name, model_name, exc)

    raise RuntimeError(f"All ADK models failed for {name}: {last_exc}")


async def run_genai_structured(
    *,
    name: str,
    instruction: str,
    prompt: str,
    output_schema: Type[BaseModel],
    models: Optional[List[str]] = None,
    temperature: float = 0.1,
    max_output_tokens: int = 700,
    timeout: Optional[float] = None,
    feature: str = "rag_answer",
    db: Optional[object] = None,
    user: Optional[object] = None,
    trace_id: Optional[str] = None,
    agent_run_id: Optional[str] = None,
) -> Tuple[str, str]:
    """Direct google-genai call with response_schema via unified llm_call()."""
    from app.ai.llm_gateway import llm_call

    if not has_adk_credentials():
        raise RuntimeError("GOOGLE_API_KEY is not configured")

    config = types.GenerateContentConfig(
        system_instruction=instruction,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
        response_mime_type="application/json",
        response_schema=output_schema,
        thinking_config=types.ThinkingConfig(thinking_budget=0),
    )
    resp, model_name, _ = await llm_call(
        feature,
        prompt,
        config=config,
        db=db,  # type: ignore[arg-type]
        user=user,  # type: ignore[arg-type]
        trace_id=trace_id,
        agent_run_id=agent_run_id,
        timeout_seconds=timeout or TOTAL_BUDGET_SEC,
    )
    text = (getattr(resp, "text", None) or "").strip()
    if not text:
        raise RuntimeError(f"Empty structured response from {model_name}")
    logger.info("GenAI %s answered with model=%s", name, model_name)
    return text, model_name


async def stream_genai_text(
    *,
    name: str,
    instruction: str,
    prompt: str,
    models: Optional[List[str]] = None,
    temperature: float = 0.2,
    max_output_tokens: int = 700,
) -> AsyncIterator[Tuple[str, str]]:
    """Yield (token_text, model_name) chunks from google-genai streaming with fallback."""
    if not has_adk_credentials():
        raise RuntimeError("GOOGLE_API_KEY is not configured")

    client = _get_genai_client()
    candidates = [m for m in (models or default_model_chain()) if not circuit_breaker.is_open(m)]
    if not candidates:
        candidates = list(models or default_model_chain())[:1]

    deadline = time.monotonic() + TOTAL_BUDGET_SEC
    last_exc: Optional[Exception] = None

    for idx, model_name in enumerate(candidates):
        remaining = deadline - time.monotonic()
        if remaining <= 0.2:
            break
        per_model_timeout = PRIMARY_TIMEOUT_SEC if idx == 0 else FALLBACK_TIMEOUT_SEC
        config = types.GenerateContentConfig(
            system_instruction=instruction,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )
        if "3.5-flash-lite" not in model_name:
            config.thinking_config = types.ThinkingConfig(thinking_budget=0)

        emitted = False
        try:
            stream = await asyncio.wait_for(
                client.aio.models.generate_content_stream(
                    model=model_name,
                    contents=prompt,
                    config=config,
                ),
                timeout=min(HEDGE_DELAY_SEC if idx == 0 and len(candidates) > 1 else per_model_timeout, remaining),
            )
            async for chunk in stream:
                txt = getattr(chunk, "text", None)
                if txt:
                    emitted = True
                    yield txt, model_name
            if emitted:
                circuit_breaker.record_success(model_name)
                logger.info("GenAI stream %s answered with model=%s", name, model_name)
                return
            raise RuntimeError(f"Empty stream from {model_name}")
        except Exception as exc:
            last_exc = exc
            circuit_breaker.record_failure(model_name)
            logger.warning("GenAI stream %s failed on %s: %s", name, model_name, exc)
            if emitted:
                return

    raise RuntimeError(f"All GenAI stream models failed for {name}: {last_exc}")


TModel = TypeVar("TModel", bound=BaseModel)


def _classify_error_code(exc: Exception) -> str:
    msg = str(exc).lower()
    if isinstance(exc, asyncio.TimeoutError) or "timeout" in msg:
        return "model_timeout"
    if "429" in msg or "rate" in msg or "quota" in msg or "resource_exhausted" in msg:
        return "rate_limited"
    return "invalid_output"


async def generate_structured_with_repair(
    *,
    name: str,
    instruction: str,
    prompt: str,
    output_schema: Type[TModel],
    models: Optional[List[str]] = None,
    temperature: float = 0.1,
    max_output_tokens: int = 700,
    timeout: Optional[float] = None,
    feature: str = "rag_answer",
    db: Optional[object] = None,
    user: Optional[object] = None,
    trace_id: Optional[str] = None,
) -> Tuple[Optional[TModel], Optional[str], Optional[str]]:
    """Call structured generation; on JSON/Pydantic validation failure, retry once with repair prompt."""
    from app.ai.llm_gateway import BudgetExceededError, FeatureDisabledError

    if not has_adk_credentials():
        return None, None, None

    raw_text: str = ""
    used_model: Optional[str] = None
    try:
        raw_text, used_model = await run_genai_structured(
            name=name,
            instruction=instruction,
            prompt=prompt,
            output_schema=output_schema,
            models=models,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            timeout=timeout,
            feature=feature,
            db=db,
            user=user,
            trace_id=trace_id,
        )
        parsed = output_schema.model_validate(json.loads(raw_text))
        return parsed, used_model, None
    except (BudgetExceededError, FeatureDisabledError):
        raise
    except (json.JSONDecodeError, ValidationError) as val_err:
        logger.warning("%s validation failed, attempting single repair: %s", name, val_err)
        repair_prompt = (
            f"Your previous JSON failed schema validation with error:\n{val_err}\n\n"
            f"Previous output:\n{raw_text[:800]}\n\n"
            f"Return ONLY valid JSON matching the schema for:\n{prompt[:1200]}"
        )
        try:
            repaired_raw, used_model = await run_genai_structured(
                name=f"{name}_repair",
                instruction=instruction,
                prompt=repair_prompt,
                output_schema=output_schema,
                models=[used_model] if used_model else models,
                temperature=0.0,
                max_output_tokens=max_output_tokens,
                timeout=timeout,
                feature=feature,
                db=db,
                user=user,
                trace_id=trace_id,
            )
            parsed = output_schema.model_validate(json.loads(repaired_raw))
            return parsed, used_model, None
        except (BudgetExceededError, FeatureDisabledError):
            raise
        except Exception as repair_exc:
            logger.warning("%s repair also failed: %s", name, repair_exc)
            return None, used_model, _classify_error_code(repair_exc)
    except Exception as exc:
        logger.warning("%s generation failed: %s", name, exc)
        return None, used_model, _classify_error_code(exc)
