import asyncio
import hashlib
import logging
import math
import uuid
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import nh3
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.media_agent import (
    analyze_document_text,
    analyze_image_multimodal,
    normalize_suggested_category,
)
from app.ai.embeddings import embed_query, embed_texts_with_stats
from app.ai.extraction import extract_pages_async, ocr_image_bytes
from app.core.config import get_settings
from app.core.errors import NotFoundError, PermissionDenied, ValidationError
from app.db.models.category import Category
from app.db.models.content import Content
from app.db.models.media import MediaAsset
from app.db.models.user import User, UserRole
from app.db.session import async_session_factory
from app.repositories.chunk_repo import cosine_similarity, rrf_fuse
from app.schemas.media import MediaAssetResponse, MediaAssetUpdate
from app.services.cover_processing import validate_and_process_cover
from app.services.cover_storage import get_cover_storage
from app.services.media_processing import validate_and_process_media
from app.services.storage_backend import get_media_storage

logger = logging.getLogger("aicms.services.media")
settings = get_settings()

_MEDIA_ANALYSIS_SEM = asyncio.Semaphore(2)
MEDIA_ANALYSIS_TIMEOUT = 90.0


def _clean_text(val: Optional[str], max_len: int = 20000) -> Optional[str]:
    if val is None:
        return None
    return nh3.clean(val, tags=set()).strip()[:max_len]


def _clean_list(vals: Optional[List[str]], max_items: int = 10) -> List[str]:
    if not vals:
        return []
    out: List[str] = []
    seen = set()
    for item in vals:
        cleaned = nh3.clean(str(item), tags=set()).strip()[:60]
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            out.append(cleaned)
        if len(out) >= max_items:
            break
    return out


class MediaService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    def to_response(
        self, asset: MediaAsset, score: Optional[float] = None
    ) -> MediaAssetResponse:
        prefix = settings.API_V1_PREFIX
        return MediaAssetResponse(
            id=asset.id,
            owner_id=asset.owner_id,
            kind=asset.kind,
            filename=asset.filename,
            mime_type=asset.mime_type,
            file_size=asset.file_size,
            width=asset.width,
            height=asset.height,
            exif=asset.exif,
            dominant_colors=asset.dominant_colors,
            ai_description=asset.ai_description,
            ai_category=asset.ai_category,
            ai_tags=asset.ai_tags,
            ai_objects=asset.ai_objects,
            visual_context=asset.visual_context,
            alt_text=asset.alt_text,
            ocr_text=asset.ocr_text,
            analysis_status=asset.analysis_status,
            analysis_error=asset.analysis_error,
            thumbnail_url=(
                f"{prefix}/media/{asset.id}/thumbnail" if asset.thumbnail_path else None
            ),
            file_url=f"{prefix}/media/{asset.id}/file",
            score=score,
            created_at=asset.created_at,
        )

    async def get_accessible(self, media_id: str, user: User) -> MediaAsset:
        res = await self.db.execute(select(MediaAsset).where(MediaAsset.id == media_id))
        asset = res.scalar_one_or_none()
        if not asset:
            raise NotFoundError("MediaAsset", media_id)
        if user.role != UserRole.ADMIN and asset.owner_id != user.id:
            raise NotFoundError("MediaAsset", media_id)
        return asset

    async def upload_media(
        self, owner: User, filename: str, content_type: Optional[str], raw: bytes
    ) -> MediaAsset:
        processed = validate_and_process_media(raw, filename, content_type)
        asset_id = str(uuid.uuid4())
        ext = Path(filename or "").suffix.lower() or ".bin"
        storage_path = f"{owner.id}/{asset_id}/{uuid.uuid4().hex}{ext}"

        storage = get_media_storage()
        stored_path = await storage.put(
            storage_path, processed.clean_bytes, content_type=processed.mime_type
        )
        thumb_path: Optional[str] = None
        if processed.thumbnail_bytes:
            thumb_rel = f"{owner.id}/{asset_id}/thumb_400.webp"
            thumb_path = await storage.put(
                thumb_rel, processed.thumbnail_bytes, content_type="image/webp"
            )

        exif_data = dict(processed.exif or {})
        exif_data["sha256"] = hashlib.sha256(processed.clean_bytes).hexdigest()

        asset = MediaAsset(
            id=asset_id,
            owner_id=owner.id,
            kind=processed.kind,
            filename=Path(filename or "upload").name[:255],
            mime_type=processed.mime_type,
            file_size=len(processed.clean_bytes),
            storage_path=stored_path,
            thumbnail_path=thumb_path,
            width=processed.width,
            height=processed.height,
            exif=exif_data,
            dominant_colors=processed.dominant_colors,
            analysis_status="pending",
        )
        self.db.add(asset)
        await self.db.commit()
        await self.db.refresh(asset)
        return asset

    async def list_media(
        self,
        user: User,
        *,
        kind: Optional[str] = None,
        category: Optional[str] = None,
        tag: Optional[str] = None,
        limit: int = 50,
    ) -> List[MediaAsset]:
        stmt = select(MediaAsset).order_by(MediaAsset.created_at.desc())
        if user.role != UserRole.ADMIN:
            stmt = stmt.where(MediaAsset.owner_id == user.id)
        if kind:
            stmt = stmt.where(MediaAsset.kind == kind)
        if category:
            stmt = stmt.where(MediaAsset.ai_category.ilike(f"%{category}%"))
        rows = list((await self.db.execute(stmt.limit(limit * 2))).scalars().all())
        if tag:
            t_low = tag.strip().lower()
            rows = [
                r
                for r in rows
                if any(t_low in str(t).lower() for t in (r.ai_tags or []))
            ]
        return rows[:limit]

    async def analyze_asset(self, media_id: str) -> Optional[MediaAsset]:
        res = await self.db.execute(select(MediaAsset).where(MediaAsset.id == media_id))
        asset = res.scalar_one_or_none()
        if not asset:
            return None

        asset.analysis_status = "analyzing"
        asset.analysis_error = None
        await self.db.commit()

        try:
            await asyncio.wait_for(
                self._analyze_inner(asset), timeout=MEDIA_ANALYSIS_TIMEOUT
            )
            return asset
        except asyncio.TimeoutError:
            await self.db.rollback()
            await self._set_analysis_failed(media_id, "Media analysis timed out.")
            await self.db.refresh(asset)
            return asset
        except Exception as exc:
            logger.exception("Media analysis failed for %s: %s", media_id, exc)
            await self.db.rollback()
            await self._set_analysis_failed(media_id, str(exc)[:500])
            await self.db.refresh(asset)
            return asset

    async def _set_analysis_failed(self, media_id: str, error_msg: str) -> None:
        res = await self.db.execute(select(MediaAsset).where(MediaAsset.id == media_id))
        asset = res.scalar_one_or_none()
        if asset:
            asset.analysis_status = "failed"
            asset.analysis_error = error_msg
            await self.db.commit()

    async def _analyze_inner(self, asset: MediaAsset) -> None:
        # Skip re-analyzing identical unchanged files for the same owner
        file_sha = (asset.exif or {}).get("sha256")
        if file_sha:
            prev_rows = (
                await self.db.execute(
                    select(MediaAsset).where(
                        MediaAsset.owner_id == asset.owner_id,
                        MediaAsset.id != asset.id,
                        MediaAsset.analysis_status == "done",
                    )
                )
            ).scalars().all()
            match = next(
                (r for r in prev_rows if isinstance(r.exif, dict) and r.exif.get("sha256") == file_sha),
                None,
            )
            if match is not None:
                asset.ai_description = match.ai_description
                asset.ai_category = match.ai_category
                asset.ai_tags = match.ai_tags
                asset.ai_objects = match.ai_objects
                asset.visual_context = match.visual_context
                asset.ocr_text = match.ocr_text
                asset.alt_text = match.alt_text
                asset.embedding = match.embedding
                asset.analysis_status = "done"
                asset.analysis_error = None
                await self.db.commit()
                await self.db.refresh(asset)
                return

        raw_bytes = await get_media_storage().get(asset.storage_path)
        cat_rows = (await self.db.execute(select(Category.name))).scalars().all()
        existing_cats = [name for name in cat_rows if name.casefold() != "others"] + ["Others"]

        if asset.kind == "image":
            last_exc: Optional[Exception] = None
            analysis = None
            for attempt in range(3):
                try:
                    analysis = await analyze_image_multimodal(
                        raw_bytes,
                        asset.mime_type,
                        existing_cats,
                        filename=asset.filename,
                    )
                    break
                except Exception as exc:
                    last_exc = exc
                    if attempt < 2:
                        await asyncio.sleep(0.5 * (2**attempt))
            if analysis is None:
                raise last_exc or RuntimeError("Image analysis failed")

            asset.ai_description = _clean_text(analysis.description, 1000)
            asset.ai_category = normalize_suggested_category(
                analysis.category, existing_cats, analysis.confidence
            )
            exif_data = dict(asset.exif or {})
            exif_data["confidence"] = analysis.confidence
            exif_data["needs_review"] = analysis.confidence < 0.6
            asset.exif = exif_data
            asset.ai_tags = _clean_list(analysis.tags, 8)
            asset.ai_objects = _clean_list(analysis.objects, 10)
            asset.visual_context = _clean_text(analysis.visual_context, 500)
            asset.ocr_text = _clean_text(analysis.text_in_image, 20000)
            asset.alt_text = _clean_text(analysis.alt_text, 200)
        else:
            import tempfile

            ext = Path(asset.filename or "").suffix.lower() or ".txt"
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(raw_bytes)
                tmp_path = Path(tmp.name)
            try:
                pages = await extract_pages_async(tmp_path, ext)
            finally:
                tmp_path.unlink(missing_ok=True)
            joined = "\n\n".join(txt for _, txt in pages)[:20000]
            asset.ocr_text = _clean_text(joined, 20000)

            # Never overwrite a user-reviewed description with automated re-analysis,
            # unless the stored description is detectably stale (raw text prefix or truncation).
            exif_meta = dict(asset.exif or {})
            if exif_meta.get("user_reviewed") and asset.ai_description:
                desc = (asset.ai_description or "").strip()
                ocr = (asset.ocr_text or "").strip()
                is_stale_prefix = bool(
                    desc and ocr and len(desc) >= 40 and desc[:60].lower() == ocr[:60].lower()
                )
                is_trunc = desc.endswith("...") or desc.endswith("…")
                if not is_stale_prefix and not is_trunc:
                    asset.analysis_status = "done"
                    asset.analysis_error = None
                    await self.db.commit()
                    await self.db.refresh(asset)
                    return
                # Stale: clear the flag and fall through to Gemini
                exif_meta.pop("user_reviewed", None)
                exif_meta.pop("needs_review", None)
                asset.exif = exif_meta

            doc_analysis = await analyze_document_text(
                joined,
                existing_cats,
                filename=asset.filename,
            )
            asset.ai_description = _clean_text(doc_analysis.summary, 1000)
            asset.ai_category = normalize_suggested_category(
                doc_analysis.suggested_category, existing_cats, doc_analysis.confidence
            )
            asset.ai_tags = _clean_list(doc_analysis.topics, 8)
            asset.ai_objects = []
            asset.alt_text = _clean_text(doc_analysis.title or asset.filename, 200)
            exif_meta["language"] = doc_analysis.language
            exif_meta["confidence"] = doc_analysis.confidence
            exif_meta["needs_review"] = doc_analysis.confidence < 0.6
            exif_meta["auto_extract"] = False
            asset.exif = exif_meta

        embed_text = " ".join(
            p
            for p in [
                asset.ai_description or "",
                " ".join(asset.ai_tags or []),
                " ".join(asset.ai_objects or []),
                (asset.ocr_text or "")[:1500],
            ]
            if p
        ).strip()
        if embed_text:
            vecs, _ = await embed_texts_with_stats([embed_text], task="RETRIEVAL_DOCUMENT")
            if vecs and vecs[0]:
                asset.embedding = vecs[0]

        asset.analysis_status = "done"
        asset.analysis_error = None
        await self.db.commit()
        await self.db.refresh(asset)

    async def update_metadata(
        self, media_id: str, user: User, payload: MediaAssetUpdate
    ) -> MediaAsset:
        asset = await self.get_accessible(media_id, user)
        if payload.ai_description is not None:
            asset.ai_description = _clean_text(payload.ai_description, 1000)
            exif_meta = dict(asset.exif or {})
            exif_meta["user_reviewed"] = True
            exif_meta["needs_review"] = False
            asset.exif = exif_meta
        if payload.ai_category is not None:
            asset.ai_category = _clean_text(payload.ai_category, 120)
        if payload.ai_tags is not None:
            asset.ai_tags = _clean_list(payload.ai_tags, 15)
        if payload.ai_objects is not None:
            asset.ai_objects = _clean_list(payload.ai_objects, 20)
        if payload.visual_context is not None:
            asset.visual_context = _clean_text(payload.visual_context, 500)
        if payload.alt_text is not None:
            asset.alt_text = _clean_text(payload.alt_text, 200)
        if payload.ocr_text is not None:
            asset.ocr_text = _clean_text(payload.ocr_text, 20000)

        embed_text = " ".join(
            p
            for p in [
                asset.ai_description or "",
                " ".join(asset.ai_tags or []),
                " ".join(asset.ai_objects or []),
                (asset.ocr_text or "")[:1500],
            ]
            if p
        ).strip()
        if embed_text:
            vecs, _ = await embed_texts_with_stats([embed_text], task="RETRIEVAL_DOCUMENT")
            if vecs and vecs[0]:
                asset.embedding = vecs[0]

        await self.db.commit()
        await self.db.refresh(asset)
        return asset

    async def delete_media(self, media_id: str, user: User) -> None:
        asset = await self.get_accessible(media_id, user)
        storage = get_media_storage()
        await storage.delete(asset.storage_path)
        if asset.thumbnail_path:
            await storage.delete(asset.thumbnail_path)
        await self.db.delete(asset)
        await self.db.commit()

    async def search_media(
        self,
        query: str,
        user: User,
        *,
        kind: Optional[str] = None,
        category: Optional[str] = None,
        tag: Optional[str] = None,
        limit: int = 20,
    ) -> List[Tuple[MediaAsset, float]]:
        q_clean = (query or "").strip()
        if not q_clean:
            items = await self.list_media(user, kind=kind, category=category, tag=tag, limit=limit)
            return [(a, 1.0) for a in items]

        q_vec = await embed_query(q_clean)
        q_dim = len(q_vec)
        dialect = self.db.bind.dialect.name if self.db.bind is not None else "sqlite"

        if dialect == "postgresql" and q_dim == 768:
            vec_literal = "[" + ",".join(f"{float(v):.6f}" for v in q_vec) + "]"
            owner_clause = "" if user.role == UserRole.ADMIN else "AND owner_id = :owner_id"
            params: Dict[str, object] = {"vec": vec_literal, "q": q_clean, "lim": limit * 2}
            if user.role != UserRole.ADMIN:
                params["owner_id"] = user.id

            vec_sql = text(
                f"SELECT id, 1 - (embedding <=> CAST(:vec AS vector)) AS sim "
                f"FROM media_assets WHERE embedding IS NOT NULL {owner_clause} "
                f"ORDER BY embedding <=> CAST(:vec AS vector) LIMIT :lim"
            )
            kw_sql = text(
                f"SELECT id, ts_rank_cd(search_tsv, plainto_tsquery('english', :q)) AS rank "
                f"FROM media_assets WHERE search_tsv @@ plainto_tsquery('english', :q) {owner_clause} "
                f"ORDER BY rank DESC LIMIT :lim"
            )
            vec_rows = (await self.db.execute(vec_sql, params)).fetchall()
            kw_rows = (await self.db.execute(kw_sql, params)).fetchall()
            vec_ids = [r[0] for r in vec_rows if (r[1] or 0) >= 0.30]
            kw_ids = [r[0] for r in kw_rows]
            fused = rrf_fuse(vec_ids, kw_ids)
            if not fused:
                return []
            assets = (
                await self.db.execute(select(MediaAsset).where(MediaAsset.id.in_(list(fused.keys()))))
            ).scalars().all()
            by_id = {a.id: a for a in assets}
            out = [(by_id[mid], round(sc, 6)) for mid, sc in fused.items() if mid in by_id]
        else:
            all_items = await self.list_media(user, kind=kind, category=category, tag=tag, limit=200)
            vec_scored: List[Tuple[float, str]] = []
            kw_scored: List[Tuple[int, str]] = []
            q_tokens = [w.lower() for w in q_clean.split() if len(w) > 1]
            for a in all_items:
                if a.embedding and len(a.embedding) == q_dim:
                    sim = cosine_similarity(q_vec, a.embedding)
                    if sim >= 0.25:
                        vec_scored.append((sim, a.id))
                hay = " ".join(
                    [
                        a.filename or "",
                        a.ai_description or "",
                        a.ai_category or "",
                        " ".join(a.ai_tags or []),
                        " ".join(a.ai_objects or []),
                        a.ocr_text or "",
                    ]
                ).lower()
                hits = sum(1 for tok in q_tokens if tok in hay)
                if hits > 0:
                    kw_scored.append((hits, a.id))
            vec_scored.sort(key=lambda x: x[0], reverse=True)
            kw_scored.sort(key=lambda x: x[0], reverse=True)
            fused = rrf_fuse([i for _, i in vec_scored], [i for _, i in kw_scored])
            by_id = {a.id: a for a in all_items}
            out = [(by_id[mid], round(sc, 6)) for mid, sc in fused.items() if mid in by_id]

        if kind:
            out = [(a, sc) for a, sc in out if a.kind == kind]
        if category:
            c_low = category.lower()
            out = [(a, sc) for a, sc in out if c_low in (a.ai_category or "").lower()]
        if tag:
            t_low = tag.lower()
            out = [(a, sc) for a, sc in out if any(t_low in t.lower() for t in (a.ai_tags or []))]
        return out[:limit]

    async def find_similar(
        self, media_id: str, user: User, limit: int = 6
    ) -> List[Tuple[MediaAsset, float]]:
        target = await self.get_accessible(media_id, user)
        if not target.embedding:
            return []
        candidates = await self.list_media(user, kind=target.kind, limit=100)
        scored: List[Tuple[MediaAsset, float]] = []
        for c in candidates:
            if c.id == target.id or not c.embedding or len(c.embedding) != len(target.embedding):
                continue
            sim = cosine_similarity(target.embedding, c.embedding)
            scored.append((c, round(sim, 4)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:limit]

    async def use_as_cover(
        self, media_id: str, content_id: str, user: User, alt_text: Optional[str] = None
    ) -> Content:
        asset = await self.get_accessible(media_id, user)
        if asset.kind != "image":
            raise ValidationError("Only image assets can be used as an article cover.")

        content = (
            await self.db.execute(select(Content).where(Content.id == content_id))
        ).scalar_one_or_none()
        if not content:
            raise NotFoundError("Content", content_id)
        if user.role not in (UserRole.EDITOR, UserRole.ADMIN) and content.author_id != user.id:
            raise PermissionDenied("You can only set covers on your own articles.")

        raw_bytes = await get_media_storage().get(asset.storage_path)
        processed = validate_and_process_cover(raw_bytes, asset.filename, asset.mime_type)
        cover_storage = get_cover_storage()
        raw_urls = await cover_storage.save_variants(uuid.uuid4().hex, processed.variants)
        srcset: Dict[str, str] = {f"{k}w": v for k, v in raw_urls.items()}

        content.cover_image_url = srcset.get("1600w") or srcset.get("800w")
        content.cover_image_srcset = srcset
        content.cover_image_blur = processed.blur_data_url
        content.cover_image_alt = _clean_text(alt_text or asset.alt_text or content.title, 200)
        await self.db.commit()
        await self.db.refresh(content)
        return content


async def run_analyze_media_task(media_id: str) -> None:
    """Background task entrypoint for MediaAsset analysis (bounded to 2 concurrent)."""
    async with _MEDIA_ANALYSIS_SEM:
        async with async_session_factory() as session:
            await MediaService(session).analyze_asset(media_id)
