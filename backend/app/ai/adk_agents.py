import asyncio
import logging
import os
from typing import List, Optional, Tuple, Type

from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import BaseModel

from app.core.config import get_settings

logger = logging.getLogger("aicms.adk")
settings = get_settings()

APP_NAME = "ai_native_cms"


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


async def run_adk_agent(
    *,
    name: str,
    instruction: str,
    prompt: str,
    output_schema: Optional[Type[BaseModel]] = None,
    models: Optional[List[str]] = None,
    temperature: float = 0.2,
    max_output_tokens: int = 1024,
    timeout: float = 15.0,
) -> Tuple[str, str]:
    """Execute a Google ADK LlmAgent with InMemoryRunner and model fallback chain."""
    if not has_adk_credentials():
        raise RuntimeError("GOOGLE_API_KEY is not configured for ADK")

    _ensure_adk_env()
    candidates = models or default_model_chain()
    last_exc: Optional[Exception] = None

    for model_name in candidates:
        try:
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
            session = await runner.session_service.create_session(
                app_name=APP_NAME,
                user_id="system",
            )

            async def _collect() -> str:
                chunks: List[str] = []
                async for event in runner.run_async(
                    user_id="system",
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

            text = await asyncio.wait_for(_collect(), timeout=timeout)
            if text:
                return text, model_name
        except Exception as exc:
            last_exc = exc
            logger.warning("ADK agent %s failed on %s: %s", name, model_name, exc)

    raise RuntimeError(f"All ADK models failed for {name}: {last_exc}")
