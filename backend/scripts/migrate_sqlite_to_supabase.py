"""Migrate all relational data and 768-dim vectors from SQLite (aicms.db) to Supabase Postgres."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List, Set

from sqlalchemy import create_engine, inspect as sa_inspect, text

from app.core.config import get_settings

TABLES_IN_ORDER = [
    "users",
    "categories",
    "content",
    "content_tags",
    "content_versions",
    "approvals",
    "role_changes",
    "documents",
    "document_chunks",
    "qa_history",
    "notifications",
    "notification_preferences",
    "activity_log",
    "refresh_tokens",
    "user_api_keys",
    "passkey_credentials",
]

BATCH_SIZE = 200
TARGET_DIM = 768


def _parse_vector_or_none(raw: Any) -> tuple[str | None, bool]:
    """Return (vector_literal_or_None, was_wrong_dim)."""
    if raw is None:
        return None, False
    try:
        vec = json.loads(raw) if isinstance(raw, str) else raw
    except Exception:
        return None, True
    if not isinstance(vec, list) or len(vec) != TARGET_DIM:
        return None, True
    return "[" + ",".join(f"{float(x):.6f}" for x in vec) + "]", False


def migrate(sqlite_path: Path, pg_url: str, dry_run: bool = False) -> int:
    if not sqlite_path.exists():
        print(f"SQLite file not found: {sqlite_path}")
        return 1
    if "sqlite" in pg_url:
        print("Target URL must be PostgreSQL (DATABASE_SYNC_URL), not SQLite.")
        return 1

    s_conn = sqlite3.connect(str(sqlite_path))
    s_conn.row_factory = sqlite3.Row
    pg_engine = create_engine(pg_url)

    docs_to_reindex: Set[str] = set()
    mismatches: List[str] = []
    pg_insp = sa_inspect(pg_engine)

    try:
        with pg_engine.begin() as pg_conn:
            for table in TABLES_IN_ORDER:
                exists = s_conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
                ).fetchone()
                if not exists:
                    print(f"[SKIP] {table} missing in SQLite")
                    continue

                rows = [dict(r) for r in s_conn.execute(f"SELECT * FROM {table}").fetchall()]
                src_count = len(rows)

                if dry_run:
                    print(f"[DRY-RUN] {table}: {src_count} source rows ready")
                    continue

                if rows:
                    pg_col_types = {
                        c["name"]: str(c["type"]).upper()
                        for c in pg_insp.get_columns(table)
                    }
                    cols = [c for c in rows[0].keys() if c in pg_col_types and not (table == "document_chunks" and c == "search_tsv")]

                    col_list = ", ".join(cols)
                    placeholders = []
                    for c in cols:
                        if table in ("document_chunks", "content") and c == "embedding":
                            placeholders.append(f"CAST(:{c} AS vector)")
                        else:
                            placeholders.append(f":{c}")
                    ph_list = ", ".join(placeholders)
                    sql = text(
                        f"INSERT INTO {table} ({col_list}) VALUES ({ph_list}) ON CONFLICT DO NOTHING"
                    )

                    for i in range(0, len(rows), BATCH_SIZE):
                        batch_params: List[Dict[str, Any]] = []
                        for row in rows[i : i + BATCH_SIZE]:
                            item = {k: row[k] for k in cols}
                            for k in cols:
                                ctype = pg_col_types.get(k, "")
                                if "BOOL" in ctype and item[k] is not None:
                                    item[k] = bool(item[k])
                            if table in ("document_chunks", "content") and "embedding" in item:
                                vec_lit, wrong_dim = _parse_vector_or_none(item["embedding"])
                                item["embedding"] = vec_lit
                                if wrong_dim and table == "document_chunks":
                                    docs_to_reindex.add(str(item.get("document_id")))
                            batch_params.append(item)
                        pg_conn.execute(sql, batch_params)

                tgt_count = pg_conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() or 0
                print(f"{table:<26} source={src_count:<6} target={tgt_count:<6}")
                if tgt_count < src_count:
                    mismatches.append(f"{table}: source={src_count} > target={tgt_count}")

            if not dry_run and docs_to_reindex:
                pg_conn.execute(
                    text(
                        "UPDATE documents SET index_status = 'pending' WHERE id = ANY(:ids)"
                    ),
                    {"ids": list(docs_to_reindex)},
                )
                print(
                    f"Marked {len(docs_to_reindex)} document(s) as 'pending' due to non-{TARGET_DIM}-dim embeddings."
                )

        if mismatches:
            print("ROW COUNT MISMATCH:", "; ".join(mismatches))
            return 1
        print("Migration completed successfully." if not dry_run else "Dry-run complete.")
        return 0
    finally:
        s_conn.close()
        pg_engine.dispose()


if __name__ == "__main__":
    settings = get_settings()
    parser = argparse.ArgumentParser()
    parser.add_argument("--sqlite-path", default="./aicms.db")
    parser.add_argument("--pg-url", default=settings.DATABASE_SYNC_URL)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    sys.exit(migrate(Path(args.sqlite_path), args.pg_url, dry_run=args.dry_run))
