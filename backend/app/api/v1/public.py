from datetime import datetime
import json
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.crypto import decrypt_bytes

from app.db.session import get_db
from app.schemas.public import (
    PublicArticleDetail,
    PublicArticleListResponse,
    PublicAskRequest,
    PublicAskResponse,
    PublicCategoryOut,
    PublicChatRequest,
    PublicLandingResponse,
    PublicTagOut,
    PublicTranslateArticleResponse,
    PublicTranslateRequest,
    PublicTranslateResponse,
)
from app.services.public_service import PublicService

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/public", tags=["public"])


@router.get("/landing", response_model=PublicLandingResponse)
async def get_public_landing(db: AsyncSession = Depends(get_db)):
    return await PublicService(db).get_landing()


@router.get("/articles", response_model=PublicArticleListResponse)
async def list_public_articles(
    category: Optional[str] = None,
    tag: Optional[str] = None,
    q: Optional[str] = None,
    date_from: Optional[datetime] = Query(default=None, alias="from"),
    date_to: Optional[datetime] = Query(default=None, alias="to"),
    sort: str = Query(default="newest", pattern="^(newest|oldest|popular|relevant)$"),
    page: int = Query(default=1, ge=1),
    size: Optional[int] = Query(default=None, ge=1, le=50),
    page_size: Optional[int] = Query(default=None, ge=1, le=50),
    limit: Optional[int] = Query(default=None, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    effective_size = page_size or limit or size or 12
    return await PublicService(db).list_articles(
        category_slug=category,
        tag=tag,
        q=q,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        page=page,
        size=effective_size,
    )


@router.get("/search", response_model=PublicArticleListResponse)
@limiter.limit("30/minute")
async def search_public_articles(
    request: Request,
    q: str = Query(..., min_length=1, max_length=200),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=12, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    return await PublicService(db).list_articles(q=q, page=page, size=size)


@router.get("/articles/{slug}", response_model=PublicArticleDetail)
async def get_public_article(slug: str, db: AsyncSession = Depends(get_db)):
    return await PublicService(db).get_article_by_slug(slug)


@router.post("/articles/{slug}/view")
async def increment_article_view(slug: str, db: AsyncSession = Depends(get_db)):
    views = await PublicService(db).record_view(slug)
    return {"slug": slug, "view_count": views}


@router.get("/categories", response_model=List[PublicCategoryOut])
async def list_public_categories(db: AsyncSession = Depends(get_db)):
    return await PublicService(db).list_categories()


@router.get("/tags", response_model=List[PublicTagOut])
async def list_public_tags(db: AsyncSession = Depends(get_db)):
    return await PublicService(db).list_tags()


@router.post("/ask", response_model=PublicAskResponse)
@limiter.limit("20/minute")
async def ask_library(
    request: Request,
    payload: PublicAskRequest,
    db: AsyncSession = Depends(get_db),
):
    return await PublicService(db).ask_library(payload.question)


def _sse_stream(async_gen):
    async def _gen():
        async for evt in async_gen:
            yield f"data: {json.dumps(evt)}\n\n"
    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/articles/{slug}/ask", response_model=PublicAskResponse)
@limiter.limit("20/minute")
async def ask_single_article(
    request: Request,
    slug: str,
    payload: PublicAskRequest,
    db: AsyncSession = Depends(get_db),
):
    if "text/event-stream" in request.headers.get("accept", "").lower():
        return _sse_stream(PublicService(db).stream_ask_article(slug, payload.question))
    return await PublicService(db).ask_article(slug, payload.question)


@router.post("/articles/{slug}/ask/stream")
@limiter.limit("20/minute")
async def ask_single_article_stream(
    request: Request,
    slug: str,
    payload: PublicAskRequest,
    db: AsyncSession = Depends(get_db),
):
    return _sse_stream(PublicService(db).stream_ask_article(slug, payload.question))


@router.post("/chat", response_model=PublicAskResponse)
@limiter.limit("10/minute")
async def public_chat(
    request: Request,
    payload: PublicChatRequest,
    db: AsyncSession = Depends(get_db),
):
    if "text/event-stream" in request.headers.get("accept", "").lower():
        return _sse_stream(
            PublicService(db).stream_chat(
                message=payload.message,
                history=payload.history,
                article_slug=payload.article_slug,
                role=payload.role,
                current_route=payload.current_route,
            )
        )
    return await PublicService(db).chat(
        message=payload.message,
        history=payload.history,
        article_slug=payload.article_slug,
        role=payload.role,
        current_route=payload.current_route,
    )


@router.post("/chat/stream")
@limiter.limit("10/minute")
async def public_chat_stream(
    request: Request,
    payload: PublicChatRequest,
    db: AsyncSession = Depends(get_db),
):
    return _sse_stream(
        PublicService(db).stream_chat(
            message=payload.message,
            history=payload.history,
            article_slug=payload.article_slug,
            role=payload.role,
            current_route=payload.current_route,
        )
    )


@router.post("/articles/{slug}/translate-summary", response_model=PublicTranslateResponse)
@limiter.limit("20/minute")
async def translate_article_summary(
    request: Request,
    slug: str,
    payload: PublicTranslateRequest,
    db: AsyncSession = Depends(get_db),
):
    return await PublicService(db).translate_article_summary(slug, payload.language)


@router.post("/articles/{slug}/translate-article", response_model=PublicTranslateArticleResponse)
@limiter.limit("20/minute")
async def translate_article_for_listen(
    request: Request,
    slug: str,
    payload: PublicTranslateRequest,
    db: AsyncSession = Depends(get_db),
):
    return await PublicService(db).translate_article_for_listen(slug, payload.language)


@router.post("/articles/{slug}/listen-audio")
@limiter.limit("20/minute")
async def listen_article_audio(
    request: Request,
    slug: str,
    payload: PublicTranslateRequest,
    db: AsyncSession = Depends(get_db),
):
    audio_bytes = await PublicService(db).generate_listen_audio(slug, payload.language)
    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={"Cache-Control": "public, max-age=3600"},
    )


_COVER_FILENAME_RE = re.compile(r"^[0-9a-f]{32}-(?:1600|800|400)\.webp$")


@router.get("/covers/{filename}")
async def serve_cover_image(filename: str):
    settings = get_settings()
    if settings.is_production or not _COVER_FILENAME_RE.match(filename):
        raise HTTPException(status_code=404, detail="Cover image not found")
    covers_dir = settings.upload_path / "covers"
    path = (covers_dir / filename).resolve()
    if not str(path).startswith(str(covers_dir.resolve())) or not path.is_file():
        raise HTTPException(status_code=404, detail="Cover image not found")
    return Response(
        content=decrypt_bytes(path.read_bytes()),
        media_type="image/webp",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "public, max-age=31536000, immutable",
        },
    )
