import asyncio
import logging
from typing import Optional

logger = logging.getLogger("aicms.ai_assist")

import nh3
from fastapi import APIRouter, Depends, File, Form, UploadFile
from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.genai import types
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.adk_agents import APP_NAME, _ensure_adk_env, has_adk_credentials, run_adk_agent
from app.ai.gemini_client import gemini_client
from app.core.config import get_settings
from app.core.deps import require_roles
from app.db.models.user import User, UserRole
from app.db.session import get_db
from app.schemas.ai import AIGenerateRequest, AIGenerateResponse
from app.schemas.content import ContentCreate
from app.services.activity_service import ActivityService
from app.services.content_service import ContentService

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/generate", response_model=AIGenerateResponse)
async def generate_draft(
    payload: AIGenerateRequest,
    current_user: User = Depends(require_roles(UserRole.USER, UserRole.EDITOR, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    category_names = list(
        (await ContentService(db).list_categories())
    )
    allowed_categories = [
        category.name for category in category_names if category.slug != "others"
    ] + ["Others"]
    draft, model_used = await gemini_client.generate_draft(
        topic=payload.topic,
        tone=payload.tone,
        word_count=payload.word_count,
        categories=allowed_categories,
    )

    content_id = None
    if payload.save_as_draft and current_user.role == UserRole.USER:
        created = await ContentService(db).create_content(
            payload=ContentCreate(
                title=draft.title,
                body_html=draft.body_html,
                summary=draft.summary,
                category_id=payload.category_id or draft.suggested_category,
                tags=draft.tags,
            ),
            actor=current_user,
            created_by_agent=True,
        )
        content_id = created.id
    else:
        await ActivityService(db).log(
            actor_type="agent",
            actor_id=current_user.id,
            actor_role=current_user.role.value,
            action="ai.generate_preview",
            entity_type="content",
            details={"topic": payload.topic, "model": model_used},
        )
        await db.commit()

    return AIGenerateResponse(
        draft=draft,
        content_id=content_id,
        created_by_agent=True,
        model_used=model_used,
    )


class CoverIdeaRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    summary: Optional[str] = Field(default=None, max_length=1000)


class CoverIdeaResponse(BaseModel):
    idea: str


class SuggestAltResponse(BaseModel):
    alt_text: str


@router.post("/cover-idea", response_model=CoverIdeaResponse)
async def suggest_cover_idea(
    payload: CoverIdeaRequest,
    current_user: User = Depends(require_roles(UserRole.USER, UserRole.EDITOR, UserRole.ADMIN)),
):
    if has_adk_credentials():
        try:
            text, _ = await run_adk_agent(
                name="cover_idea_agent",
                instruction=(
                    "Suggest one concise editorial cover photo or illustration search idea "
                    "(one sentence, under 25 words, no quotes) matching the article title and summary."
                ),
                prompt=f"Title: {payload.title}\nSummary: {payload.summary or 'N/A'}",
                temperature=0.6,
                max_output_tokens=80,
                timeout=12.0,
            )
            if text:
                return CoverIdeaResponse(idea=nh3.clean(text, tags=set()).strip())
        except Exception as exc:
            logger.warning("Cover idea generation failed: %s", exc)
    return CoverIdeaResponse(
        idea=f"Warm editorial photograph illustrating {payload.title.strip()} with clean negative space."
    )


@router.post("/suggest-alt", response_model=SuggestAltResponse)
async def suggest_cover_alt(
    file: Optional[UploadFile] = File(default=None),
    title: Optional[str] = Form(default=None),
    current_user: User = Depends(require_roles(UserRole.USER, UserRole.EDITOR, UserRole.ADMIN)),
):
    raw = await file.read() if file else b""
    mime = (file.content_type if file else None) or "image/webp"
    if raw and has_adk_credentials():
        try:
            _ensure_adk_env()
            for model_name in ["gemini-3.8-flash", "gemini-3.1-flash-lite", get_settings().GEMINI_MODEL]:
                try:
                    agent = LlmAgent(
                        name="cover_alt_text_agent",
                        model=model_name,
                        instruction=(
                            "Write concise, accessible alt text (max 135 characters) describing this "
                            "article cover image clearly without starting with 'Image of' or 'Photo of'."
                        ),
                        generate_content_config=types.GenerateContentConfig(
                            temperature=0.2,
                            max_output_tokens=80,
                        ),
                    )
                    runner = InMemoryRunner(agent=agent, app_name=APP_NAME)
                    session = await runner.session_service.create_session(
                        app_name=APP_NAME, user_id=current_user.id
                    )

                    async def _run() -> str:
                        chunks = []
                        async for ev in runner.run_async(
                            user_id=current_user.id,
                            session_id=session.id,
                            new_message=types.Content(
                                role="user",
                                parts=[
                                    types.Part.from_bytes(data=raw, mime_type=mime),
                                    types.Part(text=f"Article title context: {title or 'Article cover'}"),
                                ],
                            ),
                        ):
                            if ev.content and ev.content.parts:
                                for p in ev.content.parts:
                                    if getattr(p, "text", None):
                                        chunks.append(p.text)
                        return "".join(chunks).strip()

                    alt = nh3.clean(await asyncio.wait_for(_run(), timeout=15.0), tags=set()).strip()
                    if alt:
                        return SuggestAltResponse(alt_text=alt[:140])
                except Exception as exc:
                    logger.debug("Alt text model %s failed: %s", model_name, exc)
                    continue
        except Exception as exc:
            logger.warning("Cover alt text suggestion failed: %s", exc)
    fallback = f"Editorial cover visual for {title.strip()}" if title else "Editorial cover photograph for the article"
    return SuggestAltResponse(alt_text=fallback[:140])
