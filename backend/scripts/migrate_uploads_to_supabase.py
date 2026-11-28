"""Migrate local encrypted knowledge uploads (./uploads) to private Supabase Storage."""

import argparse
import asyncio
import sys
import uuid
from pathlib import Path

from sqlalchemy import select

from app.core.config import get_settings
from app.db.models.document import Document
from app.db.session import async_session_factory
from app.services.storage_backend import SupabaseStorageBackend


async def migrate_uploads(dry_run: bool = False, delete_local: bool = False) -> int:
    settings = get_settings()
    if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
        print("SUPABASE_URL and SUPABASE_SECRET_KEY are required.")
        return 1

    storage = SupabaseStorageBackend(
        supabase_url=settings.SUPABASE_URL,
        secret_key=settings.SUPABASE_SECRET_KEY,
        bucket=settings.SUPABASE_KNOWLEDGE_BUCKET,
    )

    migrated = 0
    skipped = 0
    failed = 0

    async with async_session_factory() as db:
        docs = (
            await db.execute(select(Document).where(Document.source_type == "upload"))
        ).scalars().all()

        for doc in docs:
            fp = doc.file_path or ""
            local_path = Path(fp)
            if not fp or not local_path.is_file():
                # Already migrated to object key or missing
                skipped += 1
                continue

            data = local_path.read_bytes()
            object_path = f"{doc.owner_id}/{doc.id}/{uuid.uuid4().hex}.bin"
            if dry_run:
                print(f"[DRY-RUN] Would upload {local_path} ({len(data)}B) -> {object_path}")
                migrated += 1
                continue

            try:
                stored_key = await storage.put(
                    object_path, data, content_type="application/octet-stream"
                )
                if not await storage.exists(stored_key):
                    raise RuntimeError(f"Uploaded object missing: {stored_key}")
                downloaded = await storage.get(stored_key)
                if len(downloaded) != len(data):
                    raise RuntimeError(
                        f"Size mismatch for {stored_key}: expected {len(data)}, got {len(downloaded)}"
                    )

                doc.file_path = stored_key
                await db.commit()
                migrated += 1
                print(f"[MIGRATED] {doc.id}: {local_path} -> {stored_key}")

                if delete_local:
                    local_path.unlink(missing_ok=True)
            except Exception as exc:
                failed += 1
                print(f"[FAILED] {doc.id} ({local_path}): {exc}")

    print(f"Summary: migrated={migrated}, skipped={skipped}, failed={failed}")
    return 1 if failed > 0 else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--delete-local", action="store_true")
    args = parser.parse_args()
    sys.exit(asyncio.run(migrate_uploads(dry_run=args.dry_run, delete_local=args.delete_local)))
