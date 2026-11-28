"""Safely reset AI-Native Journal application data while preserving accounts."""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

import httpx
from sqlalchemy import MetaData, Table, delete, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import engine
import app.db.models  # noqa: F401 - registers every ORM table in Base.metadata


# Tables here are kept intact. `alembic_version` is migration bookkeeping and is
# normally outside ORM metadata, but is explicitly allowlisted for the guard.
KEEP_TABLES = frozenset(
    {
        "users",
        "passkey_credentials",
        "user_api_keys",
        "refresh_tokens",
        "categories",
        "alembic_version",
    }
)

# Explicitly enumerate application data. A new table is never implicitly reset.
DELETE_ORDER = (
    "agent_pending_actions",
    "document_chunks",
    "content_tags",
    "content_versions",
    "approvals",
    "agent_runs",
    "agent_conversations",
    "qa_history",
    "notifications",
    "notification_preferences",
    "activity_log",
    "role_changes",
    "llm_usage",
    "media_assets",
    "documents",
    "content",
)
DELETE_TABLES = frozenset(DELETE_ORDER)
EXPECTED_TABLES = KEEP_TABLES | DELETE_TABLES
BUCKETS = ("covers", "media-library", "knowledge-uploads")
BATCH_SIZE = 100
PROJECT_NAME = "AI-Native Journal"
LOG_PATH = Path(__file__).resolve().parents[1] / "reset_app_data.log"
CACHE_DIR = Path(__file__).resolve().parents[1] / ".cache"
PRESERVED_CACHE = CACHE_DIR / "product_kb_embeddings.json"


def configure_log() -> logging.Logger:
    logger = logging.getLogger("reset_app_data")
    logger.setLevel(logging.INFO)
    handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dry-run-first reset of AI-Native Journal application data."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Report counts only (default).")
    mode.add_argument("--execute", action="store_true", help="Delete listed data and files.")
    parser.add_argument(
        "--i-understand-this-is-production",
        action="store_true",
        help="Required when ENVIRONMENT=production.",
    )
    return parser.parse_args()


def print_target_host(database_url: str) -> None:
    try:
        host = make_url(database_url).host
    except Exception:
        host = None
    print(f"Target database host: {host or '(local / socket database)'}", flush=True)


async def list_public_tables(connection: AsyncConnection) -> set[str]:
    rows = await connection.execute(
        text("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public'")
    )
    return set(rows.scalars().all())


def validate_tables(live_tables: set[str], metadata: MetaData) -> None:
    metadata_tables = {table.name for table in metadata.tables.values()}
    unexpected = (live_tables | metadata_tables) - EXPECTED_TABLES
    missing_models = (metadata_tables - {"alembic_version"}) - live_tables
    if unexpected:
        for name in sorted(unexpected):
            print(f"UNCLASSIFIED TABLE: {name}")
        raise RuntimeError("Unclassified table found; refusing to continue.")
    # A listed ORM table missing in the database is likely migration drift.
    if missing_models:
        raise RuntimeError(
            "Expected application tables are missing from the database: "
            + ", ".join(sorted(missing_models))
        )
    # Metadata additions also need a deliberate keep/delete classification.
    if metadata_tables - KEEP_TABLES - DELETE_TABLES:
        raise RuntimeError("ORM metadata contains a table without an explicit disposition.")


def table_for(name: str, metadata: MetaData) -> Table:
    return metadata.tables[name]


async def count_table(connection: AsyncConnection, table: Table) -> int:
    result = await connection.execute(select(func.count()).select_from(table))
    return int(result.scalar_one())


def storage_headers(secret: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {secret}", "apikey": secret}


async def list_bucket_objects(
    client: httpx.AsyncClient, base_url: str, headers: dict[str, str], bucket: str
) -> list[str]:
    objects: list[str] = []

    async def walk(prefix: str) -> None:
        offset = 0
        while True:
            response = await client.post(
                f"{base_url}/storage/v1/object/list/{bucket}",
                headers=headers,
                json={
                    "prefix": prefix,
                    "limit": BATCH_SIZE,
                    "offset": offset,
                    "sortBy": {"column": "name", "order": "asc"},
                },
            )
            response.raise_for_status()
            entries = response.json()
            if not isinstance(entries, list):
                raise RuntimeError(f"Unexpected Storage list response for bucket {bucket}.")
            for entry in entries:
                name = str(entry.get("name", ""))
                if not name or name in {".", ".."}:
                    continue
                path = f"{prefix}{name}"
                if entry.get("id") is None and entry.get("metadata") is None:
                    await walk(f"{path}/")
                else:
                    objects.append(path)
            offset += len(entries)
            if len(entries) < BATCH_SIZE:
                break

    await walk("")
    return objects


async def delete_bucket_objects(
    client: httpx.AsyncClient,
    base_url: str,
    headers: dict[str, str],
    bucket: str,
    objects: list[str],
) -> tuple[int, str | None]:
    deleted = 0
    for start in range(0, len(objects), BATCH_SIZE):
        batch = objects[start : start + BATCH_SIZE]
        try:
            response = await client.request(
                "DELETE",
                f"{base_url}/storage/v1/object/{bucket}",
                headers={**headers, "Content-Type": "application/json"},
                json={"prefixes": batch},
            )
            response.raise_for_status()
        except Exception as exc:
            return deleted, type(exc).__name__
        deleted += len(batch)
    return deleted, None


def clear_disk_caches(logger: logging.Logger) -> list[str]:
    """Remove files in backend/.cache except the required product KB embeddings."""
    failures: list[str] = []
    if not CACHE_DIR.exists():
        return failures
    for path in CACHE_DIR.rglob("*"):
        if not path.is_file() or path.resolve() == PRESERVED_CACHE.resolve():
            continue
        try:
            path.unlink()
        except OSError as exc:
            failures.append(str(path.relative_to(CACHE_DIR)))
            logger.warning("Could not clear on-disk cache %s (%s)", path.name, type(exc).__name__)
    for path in sorted(CACHE_DIR.rglob("*"), key=lambda item: len(item.parts), reverse=True):
        if path.is_dir():
            try:
                path.rmdir()
            except OSError:
                pass
    return failures


async def get_counts(connection: AsyncConnection, live_tables: set[str]) -> dict[str, int]:
    return {
        name: await count_table(connection, table_for(name, Base.metadata))
        for name in sorted(live_tables & (KEEP_TABLES | DELETE_TABLES))
        if name != "alembic_version"
    }


async def execute_database_reset(live_tables: set[str]) -> tuple[dict[str, int], dict[str, int]]:
    deleted: dict[str, int] = {}
    kept: dict[str, int] = {}
    async with engine.begin() as connection:
        # Counts, admin check, and deletes share the same transaction snapshot.
        counts = await get_counts(connection, live_tables)
        admin_exists = bool(
            (await connection.execute(text("SELECT EXISTS (SELECT 1 FROM public.users WHERE role = 'admin')")))
            .scalar_one()
        )
        if not admin_exists:
            raise RuntimeError("No admin user exists; refusing to reset this database.")
        for name in DELETE_ORDER:
            if name not in live_tables:
                continue
            table = table_for(name, Base.metadata)
            await connection.execute(delete(table))
            deleted[name] = counts[name]
        admin_still_exists = bool(
            (await connection.execute(text("SELECT EXISTS (SELECT 1 FROM public.users WHERE role = 'admin')")))
            .scalar_one()
        )
        if not admin_still_exists:
            raise RuntimeError("Admin row is missing after reset; rolling back.")
        kept = {
            name: counts[name]
            for name in sorted(live_tables & KEEP_TABLES)
            if name in counts
        }
        if "alembic_version" in live_tables:
            kept["alembic_version"] = int(
                (await connection.execute(text("SELECT count(*) FROM public.alembic_version"))).scalar_one()
            )
        # Verify kept table counts did not change inside the transaction.
        for name, before in kept.items():
            if name == "alembic_version":
                continue
            after = await count_table(connection, table_for(name, Base.metadata))
            if after != before:
                raise RuntimeError(f"Kept table {name} changed; rolling back.")
    return deleted, kept


async def run() -> int:
    args = parse_args()
    settings = get_settings()
    print_target_host(settings.DATABASE_URL)
    logger = configure_log()

    if settings.is_production and not args.i_understand_this_is_production:
        raise RuntimeError(
            "ENVIRONMENT=production; pass --i-understand-this-is-production to proceed."
        )
    logger.info("Reset started; mode=%s environment=%s", "execute" if args.execute else "dry-run", settings.ENVIRONMENT)

    if not settings.SUPABASE_URL.strip() or not settings.SUPABASE_SECRET_KEY.strip():
        raise RuntimeError("SUPABASE_URL and SUPABASE_SECRET_KEY are required.")

    async with engine.connect() as connection:
        live_tables = await list_public_tables(connection)
        validate_tables(live_tables, Base.metadata)
        counts = await get_counts(connection, live_tables)
        if "alembic_version" in live_tables:
            counts["alembic_version"] = int(
                (await connection.execute(text("SELECT count(*) FROM public.alembic_version"))).scalar_one()
            )

    headers = storage_headers(settings.SUPABASE_SECRET_KEY)
    bucket_objects: dict[str, list[str]] = {}
    async with httpx.AsyncClient(timeout=60.0) as client:
        for bucket in BUCKETS:
            bucket_objects[bucket] = await list_bucket_objects(
                client, settings.SUPABASE_URL.rstrip("/"), headers, bucket
            )

    print("Table row counts:")
    for name in sorted(counts):
        print(f"  {name}: {counts[name]}")
    print("Storage object counts:")
    for bucket, objects in bucket_objects.items():
        print(f"  {bucket}: {len(objects)}")

    if not args.execute:
        print("Mode: DRY RUN (no database or Storage changes)")
        logger.info("Dry-run counts collected; no application data changed.")
        return 0

    if settings.is_production:
        print("Production reset explicitly acknowledged.")
    print(f'Type exactly "{PROJECT_NAME}" or "DELETE" to continue: ', end="", flush=True)
    confirmation = input().strip()
    if confirmation not in {PROJECT_NAME, "DELETE"}:
        print("Confirmation did not match; no changes made.")
        logger.info("Execution cancelled: confirmation mismatch.")
        return 2

    # The caller must stop the API and workers first. This transaction is the
    # only database mutation and has no CASCADE behavior.
    deleted, kept = await execute_database_reset(live_tables)
    logger.info("Database transaction committed; tables deleted=%s", deleted)

    objects_deleted: dict[str, int] = {}
    storage_failures: list[str] = []
    async with httpx.AsyncClient(timeout=60.0) as client:
        for bucket in BUCKETS:
            try:
                objects_deleted[bucket], failure = await delete_bucket_objects(
                    client,
                    settings.SUPABASE_URL.rstrip("/"),
                    headers,
                    bucket,
                    bucket_objects[bucket],
                )
                if failure:
                    raise RuntimeError(f"Storage batch failed ({failure}); partial deletes: {objects_deleted[bucket]}")
            except Exception as exc:
                objects_deleted.setdefault(bucket, 0)
                storage_failures.append(bucket)
                logger.exception("Storage cleanup failed for bucket %s (%s)", bucket, type(exc).__name__)
    logger.info("Storage objects deleted=%s", objects_deleted)

    # This process has no shared memory with the stopped API process, but clearing
    # its imported cache modules makes the behavior explicit for embedded callers.
    try:
        from app.ai.cache import clear_all_rag_caches
        from app.ai import embeddings
        from app.ai import adk_agents
        from app.services import public_service

        clear_all_rag_caches()
        embeddings._chunk_emb_cache.clear()
        adk_agents._RUNNER_CACHE.clear()
        public_service._TRANSLATE_SUMMARY_CACHE.clear()
        public_service._TRANSLATE_LISTEN_CACHE.clear()
        public_service._LISTEN_AUDIO_CACHE.clear()
    except Exception as exc:  # pragma: no cover - optional integrations at script runtime
        logger.warning("Some process-local caches could not be imported for clearing: %s", type(exc).__name__)
    disk_cache_failures = clear_disk_caches(logger)

    print("Database reset complete." if not storage_failures else "Database reset complete; Storage cleanup incomplete.")
    print("Rows deleted per table:")
    for name in DELETE_ORDER:
        if name in deleted:
            print(f"  {name}: {deleted[name]}")
    print("Objects deleted per bucket:")
    for bucket in BUCKETS:
        print(f"  {bucket}: {objects_deleted.get(bucket, 0)}")
    print("Remaining rows in kept tables:")
    for name, count in sorted(kept.items()):
        print(f"  {name}: {count}")
    print(f"Admin row confirmed: yes")
    print(f"Preserved cache: {PRESERVED_CACHE}")
    print(f"Local log: {LOG_PATH}")
    logger.info("Reset completed; kept table counts=%s; admin row confirmed.", kept)
    if storage_failures or disk_cache_failures:
        print(f"Cleanup failures: storage={storage_failures}, on-disk caches={disk_cache_failures}")
        return 1
    return 0


async def _main_async() -> int:
    try:
        return await run()
    except KeyboardInterrupt:
        print("Interrupted; database transaction rolls back if it has not committed.")
        return 130
    except Exception as exc:
        logging.getLogger("reset_app_data").exception("Reset failed: %s", type(exc).__name__)
        print(f"Reset stopped: {exc}", file=sys.stderr)
        return 1
    finally:
        await engine.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(_main_async()))


if __name__ == "__main__":
    main()
