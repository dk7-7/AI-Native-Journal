# AI-Native Journal

A **human-governed, AI-assisted publishing platform and knowledge library** built with FastAPI, SQLAlchemy 2.0 Async, Alembic, Supabase (PostgreSQL + `pgvector` + Storage), Google ADK & Gemini, and Next.js 15.

## Quick Start (Local)

```powershell
# 1. Copy environment template and fill in Supabase + Gemini keys
copy .env.example .env

# 2. Backend (from backend/)
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000

# 3. Frontend (from frontend/)
npm install
npm run dev   # http://localhost:3000
```

## Quick Start (Docker Compose)

```bash
cp .env.example .env
docker compose up --build

# Optional profiles:
docker compose --profile langfuse up --build   # Self-hosted Langfuse on :3001
docker compose --profile local-db up --build   # Local pgvector Postgres on :5432
```

## Reset application data (preserves accounts)

Stop the FastAPI backend and any workers first. Take and verify a database and Storage backup; this operation cannot be undone without that backup. The script preserves `users`, passkeys, API keys, refresh tokens, `categories`, `alembic_version`, and the `vector` extension. It deletes other explicitly listed application data and empties objects from `covers`, `media-library`, and `knowledge-uploads` without removing those buckets. Existing users and their password hashes are never updated; the admin seed helper only creates an admin when one is missing.

Run from the repository root with the backend virtual environment/configuration available:

```powershell
cd backend
uv run python scripts/reset_app_data.py                 # default: dry-run
uv run python scripts/reset_app_data.py --execute        # requires confirmation prompt
```

The real run asks you to type exactly `AI-Native Journal` or `DELETE`. If `ENVIRONMENT=production`, it also requires `--i-understand-this-is-production`. An unclassified table discovered in either SQLAlchemy metadata or the live `public` schema stops the script before data changes. Database deletes run in one transaction; Storage is emptied in batches only after that transaction commits. The local run log is `backend/reset_app_data.log`; no database log row is written. Restart the backend after completion to discard its process-local caches. The on-disk `backend/.cache/product_kb_embeddings.json` is preserved.

Dry-run output format:

```text
Target database host: <host>
Table row counts:
  <table>: <rows>
  ...
Storage object counts:
  covers: <objects>
  media-library: <objects>
  knowledge-uploads: <objects>
Mode: DRY RUN (no database or Storage changes)
```

## Features Mapped to Assignment Modules
- **Editorial Publishing & Governance:** Drafts, TipTap editor, AI writing assist, editor review queue, version history, responsive WebP covers (`covers` bucket).
- **Knowledge Library & Hybrid RAG:** Fernet-encrypted `knowledge-uploads` bucket, two-phase resumable indexing, scanned PDF/image Gemini OCR, `pgvector` HNSW + `tsvector` GIN hybrid RRF search, page-level citations.
- **Media Intelligence (`/media`):** `media-library` bucket, 400w WebP thumbnails, Pillow EXIF/GPS stripping, dominant colors, `media_intelligence_agent` multimodal tagging/OCR, hybrid search, similar images, "Use as cover".
- **Multi-Agent Coordinator (`/agents`):** 4-agent registry (`workflow_coordinator_agent` + 3 specialists), guarded `cms_tools.py` (draft/suggest only; never publish/approve/delete), `AgentRun` tracking, SSE streaming, Dashboard AI activity status.
- **Observability & Evaluation:** Optional Langfuse tracing (`OBSERVABILITY_BACKEND=langfuse`), secret scrubbing, admin Monitoring panel, `scripts/eval_rag.py` + `scripts/eval_media.py` -> `docs/AI_EVALUATION_REPORT.md`.
- **Read-Only MCP Server:** `backend/mcp_server/server.py` (stdio + `POST /api/v1/mcp`) with `UserApiKey` auth and RBAC/visibility enforcement.

## Documentation
- [`ARCHITECTURE.md`](ARCHITECTURE.md) & [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- [`docs/API.md`](docs/API.md)
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md)
- [`docs/MCP.md`](docs/MCP.md)
- [`docs/AI_EVALUATION_REPORT.md`](docs/AI_EVALUATION_REPORT.md)
- [`docs/SECURITY_CHECKLIST.md`](docs/SECURITY_CHECKLIST.md)
- [`docs/TESTING_REPORT.md`](docs/TESTING_REPORT.md)
- [`docs/BUG_FIX_LIST.md`](docs/BUG_FIX_LIST.md)
- [`docs/PRESENTATION_OUTLINE.md`](docs/PRESENTATION_OUTLINE.md)

## Screenshot Checklist
- [ ] `/media`: uploaded image grid, status badges, detail drawer (tags, objects, colors, EXIF, similar images, Use as cover).
- [ ] `/knowledge`: scanned PDF OCR + live indexing progress + grounded citation answer.
- [ ] `/agents`: coordinator live run timeline + generated draft + policy refusal in Activity Log.
- [ ] `/dashboard`: AI Activity Status card + admin monitoring metrics.
