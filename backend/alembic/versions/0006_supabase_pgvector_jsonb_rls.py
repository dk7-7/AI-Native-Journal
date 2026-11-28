"""enable pgvector, JSONB, and defense-in-depth RLS policies for Supabase Postgres

Revision ID: 0006_supabase_pgvector_jsonb_rls
Revises: 0005_pgvector_fts_and_chunk_metadata
Create Date: 2026-11-27
"""

from alembic import op


revision = "0006_supabase_jsonb_rls"
down_revision = "0005_pgvector_fts_chunks"
branch_labels = None
depends_on = None

ALL_TABLES = [
    "users",
    "categories",
    "content",
    "content_tags",
    "content_versions",
    "approvals",
    "role_changes",
    "activity_log",
    "documents",
    "document_chunks",
    "qa_history",
    "notifications",
    "notification_preferences",
    "refresh_tokens",
    "user_api_keys",
    "passkey_credentials",
]


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # Convert JSON columns to JSONB for Postgres efficiency (guarded by column existence)
    jsonb_conversions = [
        ("qa_history", "citations"),
        ("qa_history", "retrieved_chunk_ids"),
        ("qa_history", "scores"),
        ("qa_history", "timings"),
        ("activity_log", "details"),
        ("activity_log", "metadata"),
        ("notifications", "payload"),
    ]
    for table, col in jsonb_conversions:
        op.execute(
            f"""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.columns
                    WHERE table_name = '{table}' AND column_name = '{col}' AND data_type = 'json'
                ) THEN
                    ALTER TABLE {table} ALTER COLUMN {col} TYPE jsonb USING {col}::jsonb;
                END IF;
            END $$;
            """
        )

    # Ensure content.embedding is vector(768) when 768-dim, or null out incompatible dims
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_name = 'content' AND column_name = 'embedding' AND data_type = 'json'
            ) THEN
                ALTER TABLE content
                ALTER COLUMN embedding TYPE vector(768)
                USING CASE
                    WHEN embedding IS NULL THEN NULL
                    WHEN json_array_length(embedding) = 768 THEN embedding::text::vector(768)
                    ELSE NULL
                END;
            END IF;
        END $$;
        """
    )

    # Enable RLS on all tables and deny anon/authenticated (FastAPI connects as postgres/service role)
    for table in ALL_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"""
            DO $$
            BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_policies
                    WHERE schemaname = 'public' AND tablename = '{table}' AND policyname = 'deny_all_anon_authenticated'
                ) THEN
                    CREATE POLICY deny_all_anon_authenticated ON {table}
                    FOR ALL TO anon, authenticated
                    USING (false) WITH CHECK (false);
                END IF;
            END $$;
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    for table in ALL_TABLES:
        op.execute(f"DROP POLICY IF EXISTS deny_all_anon_authenticated ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
