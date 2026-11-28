from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, Request, UploadFile
from fastapi.responses import Response
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.models.user import User
from app.db.session import get_db
from app.schemas.media import (
    MediaAssetResponse,
    MediaAssetUpdate,
    MediaListResponse,
    MediaUseAsCoverRequest,
)
from app.services.media_service import MediaService, run_analyze_media_task
from app.services.storage_backend import get_media_storage

router = APIRouter(prefix="/media", tags=["media"])
limiter = Limiter(key_func=get_remote_address)


@router.post("", response_model=MediaAssetResponse, status_code=201)
@limiter.limit("30/minute")
async def upload_media(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    raw = await file.read()
    svc = MediaService(db)
    asset = await svc.upload_media(
        current_user, file.filename or "upload", file.content_type, raw
    )
    background_tasks.add_task(run_analyze_media_task, asset.id)
    return svc.to_response(asset)


@router.get("", response_model=MediaListResponse)
@limiter.limit("60/minute")
async def list_media(
    request: Request,
    kind: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    tag: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = MediaService(db)
    items = await svc.list_media(current_user, kind=kind, category=category, tag=tag)
    return MediaListResponse(
        items=[svc.to_response(a) for a in items],
        total=len(items),
    )


@router.get("/search", response_model=MediaListResponse)
@limiter.limit("60/minute")
async def search_media(
    request: Request,
    q: str = Query(default=""),
    kind: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    tag: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = MediaService(db)
    scored = await svc.search_media(q, current_user, kind=kind, category=category, tag=tag)
    return MediaListResponse(
        items=[svc.to_response(a, score=sc) for a, sc in scored],
        total=len(scored),
    )


@router.get("/{media_id}", response_model=MediaAssetResponse)
@limiter.limit("60/minute")
async def get_media_detail(
    request: Request,
    media_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = MediaService(db)
    asset = await svc.get_accessible(media_id, current_user)
    return svc.to_response(asset)


@router.get("/{media_id}/file")
async def get_media_file(
    media_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = MediaService(db)
    asset = await svc.get_accessible(media_id, current_user)
    data = await get_media_storage().get(asset.storage_path)
    return Response(content=data, media_type=asset.mime_type)


@router.get("/{media_id}/thumbnail")
async def get_media_thumbnail(
    media_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = MediaService(db)
    asset = await svc.get_accessible(media_id, current_user)
    path = asset.thumbnail_path or asset.storage_path
    data = await get_media_storage().get(path)
    return Response(
        content=data,
        media_type="image/webp" if asset.thumbnail_path else asset.mime_type,
    )


@router.get("/{media_id}/similar", response_model=MediaListResponse)
@limiter.limit("60/minute")
async def get_similar_media(
    request: Request,
    media_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = MediaService(db)
    scored = await svc.find_similar(media_id, current_user)
    return MediaListResponse(
        items=[svc.to_response(a, score=sc) for a, sc in scored],
        total=len(scored),
    )


@router.patch("/{media_id}", response_model=MediaAssetResponse)
@limiter.limit("30/minute")
async def update_media_metadata(
    request: Request,
    media_id: str,
    payload: MediaAssetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = MediaService(db)
    asset = await svc.update_metadata(media_id, current_user, payload)
    return svc.to_response(asset)


@router.post("/reanalyze-flagged")
@limiter.limit("10/minute")
async def reanalyze_flagged_media(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Queue re-analysis for accessible documents with truncated/raw-prefix or failed summaries.

    When user_reviewed is set but the description is detected as stale raw text
    (e.g., saved before Gemini summarisation was implemented), the flag is cleared
    so Gemini can generate a proper summary.
    """
    svc = MediaService(db)
    rows = await svc.list_media(current_user, kind="document", limit=200)
    queued_ids: list[str] = []
    for asset in rows:
        exif = dict(asset.exif or {})
        desc = (asset.ai_description or "").strip()
        ocr = (asset.ocr_text or "").strip()
        is_prefix = bool(desc and ocr and len(desc) >= 40 and desc[:60].lower() == ocr[:60].lower())
        is_trunc = desc.endswith("...") or desc.endswith("…")
        needs_fix = asset.analysis_status == "failed" or is_prefix or is_trunc or not desc
        if not needs_fix:
            continue
        # Even user-reviewed assets are re-queued when their description is detectably stale.
        if exif.get("user_reviewed") and needs_fix:
            exif.pop("user_reviewed", None)
            exif.pop("needs_review", None)
            asset.exif = exif
        asset.analysis_status = "pending"
        asset.analysis_error = None
        queued_ids.append(asset.id)
    if queued_ids:
        await db.commit()
        for mid in queued_ids:
            background_tasks.add_task(run_analyze_media_task, mid)
    return {"queued": len(queued_ids), "media_ids": queued_ids}


@router.post("/{media_id}/reanalyze", response_model=MediaAssetResponse)
@limiter.limit("20/minute")
async def reanalyze_media(
    request: Request,
    media_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = MediaService(db)
    asset = await svc.get_accessible(media_id, current_user)
    asset.analysis_status = "pending"
    asset.analysis_error = None
    # Clear user_reviewed so _analyze_inner does not skip Gemini summarisation.
    # The user explicitly asked for re-analysis, which overrides the previous review.
    exif_meta = dict(asset.exif or {})
    exif_meta.pop("user_reviewed", None)
    exif_meta.pop("needs_review", None)
    asset.exif = exif_meta
    await db.commit()
    await db.refresh(asset)
    background_tasks.add_task(run_analyze_media_task, asset.id)
    return svc.to_response(asset)


@router.post("/{media_id}/use-as-cover")
@limiter.limit("20/minute")
async def use_media_as_cover(
    request: Request,
    media_id: str,
    payload: MediaUseAsCoverRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = MediaService(db)
    content = await svc.use_as_cover(
        media_id, payload.content_id, current_user, alt_text=payload.alt_text
    )
    return {
        "content_id": content.id,
        "cover_image_url": content.cover_image_url,
        "cover_image_srcset": content.cover_image_srcset,
        "cover_image_alt": content.cover_image_alt,
    }


@router.delete("/{media_id}", status_code=204)
@limiter.limit("30/minute")
async def delete_media(
    request: Request,
    media_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await MediaService(db).delete_media(media_id, current_user)
    return Response(status_code=204)
