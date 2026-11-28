"""One-time repair script to re-analyze MediaAsset documents with truncated or raw-prefix summaries.

Usage:
    uv run python -m scripts.reanalyze_media_documents --dry-run
    uv run python -m scripts.reanalyze_media_documents
"""

import argparse
import asyncio

from sqlalchemy import select

from app.db.models.media import MediaAsset
from app.db.session import async_session_factory
from app.services.media_service import MediaService


def is_flagged_document(asset: MediaAsset) -> bool:
    if asset.kind != "document":
        return False
    exif = asset.exif or {}
    if exif.get("user_reviewed"):
        return False
    desc = (asset.ai_description or "").strip()
    ocr = (asset.ocr_text or "").strip()
    is_prefix = bool(desc and ocr and desc[:60].lower() == ocr[:60].lower())
    is_trunc = desc.endswith("...") or desc.endswith("…")
    return asset.analysis_status == "failed" or is_prefix or is_trunc or not desc


async def main(dry_run: bool) -> int:
    async with async_session_factory() as db:
        rows = list(
            (
                await db.execute(
                    select(MediaAsset).where(MediaAsset.kind == "document")
                )
            )
            .scalars()
            .all()
        )
    flagged = [r for r in rows if is_flagged_document(r)]
    print(f"Found {len(flagged)} flagged document(s) out of {len(rows)} total documents.")
    if dry_run:
        for r in flagged:
            print(f"  [DRY-RUN] {r.id} | {r.filename} | status={r.analysis_status}")
        return len(flagged)

    sem = asyncio.Semaphore(2)
    repaired = 0

    async def _repair_one(media_id: str) -> None:
        nonlocal repaired
        async with sem:
            async with async_session_factory() as db:
                svc = MediaService(db)
                res = await svc.analyze_asset(media_id)
                if res and res.analysis_status == "done":
                    repaired += 1

    await asyncio.gather(*(_repair_one(r.id) for r in flagged))
    print(f"Repaired {repaired} / {len(flagged)} document(s).")
    return repaired


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Re-analyze flagged MediaAsset documents.")
    parser.add_argument("--dry-run", action="store_true", help="List flagged documents without modifying them.")
    args = parser.parse_args()
    asyncio.run(main(dry_run=args.dry_run))
