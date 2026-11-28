# AI-Native Journal — Application Details & Architecture

AI-Native Journal is a **human-governed, AI-assisted publishing platform and knowledge library**. Authors draft articles with AI writing assistance, submit them through an editor approval workflow before publication, and readers/users can search semantically and ask grounded, cited questions across both published articles and uploaded documents (PDF, TXT, Markdown).

---

## 1. Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | Next.js 15 (App Router, Turbopack), React 19, TypeScript, Tailwind CSS v4, TanStack React Query v5, TipTap rich-text editor, Three.js / React Three Fiber, Framer Motion, Axios, `isomorphic-dompurify` |
| **Backend** | FastAPI, Python 3.12+, Pydantic v2 (`pydantic-settings`), SQLAlchemy 2.0 Async, Alembic, `slowapi`, `nh3`, `pypdf`, `pillow`, `webauthn`, `argon2-cffi` / `pwdlib` |
| **Database** | Supabase PostgreSQL with `pgvector` (`vector(768)` + HNSW `vector_cosine_ops` index) and Full-Text Search (`tsvector` + GIN index), connected via `asyncpg` (transaction pooler `:6543`) and `psycopg` (migrations) |
| **Object Storage** | Supabase Storage (`knowledge-uploads` private bucket with Fernet `AICMSENC1:` encryption; `covers` public bucket for responsive WebP cover variants) |
| **AI & Agents** | Google Gemini (`google-genai`) & Google ADK (`google-adk`) for `gemini-embedding-001` (768-dim embeddings), structured grounded RAG Q&A, AI writing/summary assist, and product assistant |
| **Testing & Quality** | `pytest`, `pytest-asyncio`, in-memory SQLite (`aiosqlite`) with FTS5 for isolated tests, `scripts/eval_rag.py` (`evals/rag_testset.jsonl`), `ruff`, `bandit` |

---

## 2. High-Level System Architecture

```mermaid
flowchart TD
    User["Browser (Next.js 15 App)"] -->|"HTTPS / REST + SSE"| API["FastAPI Backend (/api/v1)"]

    subgraph Frontend["frontend/ (Next.js App Router)"]
        Pub["(public): Landing /, /articles, /search, /category, /tag"]
        AuthPages["(auth): /login, /register"]
        Dash["(dashboard): /dashboard, /content, /approvals, /knowledge, /admin/users"]
    end

    subgraph Backend["backend/app/"]
        Routers["API v1 Routers (auth, content, approvals, ai_assist, knowledge, public, ...)"]
        Services["Services (Content, Approval, Knowledge, Retrieval, Public, Notification)"]
        Repos["Repositories (Content, Chunk, Approval, Category, User, Activity)"]
        AI["AI Pipeline (extraction, chunking, embeddings, reranker, grounding, ADK agents)"]
    end

    API --> Routers --> Services --> Repos
    Services --> AI

    Repos -->|"asyncpg (:6543, statement_cache_size=0)"| SupaDB[("Supabase Postgres + pgvector")]
    Services -->|"Service-Role Key (Fernet-encrypted)"| SupaDocs[("Supabase Storage: knowledge-uploads")]
    Services -->|"Service-Role Key (WebP srcset)"| SupaCovers[("Supabase Storage: covers")]
    AI -->|"google-genai / ADK"| Gemini["Google Gemini API"]
```

---

## 3. Repository Structure

```text
internship-CMS/
├── backend/
│   ├── alembic/versions/          # Schema migrations (0001..0008, pgvector, GIN/HNSW, unique keys)
│   ├── app/
│   │   ├── agents/                # Guardrails, knowledge agent, ADK tool wrappers
│   │   ├── ai/                    # Extraction, chunking, embeddings, reranker, grounding, thresholds, telemetry, product_kb
│   │   ├── api/v1/                # FastAPI routers (auth, admin, dashboard, content, categories, ai_assist, approvals, activity, knowledge, notifications, public)
│   │   ├── core/                  # Config, crypto (Fernet), deps, errors, logging, security (JWT/Argon2)
│   │   ├── db/models/             # SQLAlchemy 2.0 models (User, Content, Document, DocumentChunk, Approval, etc.)
│   │   ├── repositories/          # Data access + hybrid pgvector/tsvector & SQLite FTS5 search
│   │   ├── schemas/               # Pydantic request/response contracts
│   │   ├── services/              # Business logic, storage backends, cover processing, email/notifications
│   │   └── main.py                # FastAPI app factory, lifespan startup checks, stale job sweeper
│   ├── evals/                     # RAG evaluation testset and JSON reports
│   ├── scripts/                   # eval_rag.py and migration scripts
│   └── tests/                     # Unit and API test suites
└── frontend/
    └── src/
        ├── app/
        │   ├── (auth)/            # /login, /register
        │   ├── (public)/          # / (landing + footer), /articles, /articles/[slug], /category/[slug], /tag/[tag], /search
        │   └── (dashboard)/       # /dashboard, /content, /content/[id], /all-articles, /approvals, /knowledge, /activity, /notifications, /settings/notifications, /admin/users
        ├── components/            # UI components (landing, knowledge, content, editor, public, background, notifications)
        ├── lib/                   # API client (Axios), auth context, utilities
        └── types/                 # Shared TypeScript interfaces
```

---

## 4. Database Architecture (Supabase Postgres + pgvector)

- **Connection Management ([`backend/app/db/session.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/db/session.py)):**
  - App runtime uses `postgresql+asyncpg://` over Supabase's Supavisor transaction pooler (`:6543`) with `ssl="require"`, `statement_cache_size=0`, `prepared_statement_cache_size=0`, `pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`, and `pool_recycle=300`.
  - Alembic migrations use `DATABASE_SYNC_URL` (`postgresql+psycopg://`) as the single source of truth; `create_all()` is only used for in-memory SQLite tests.
- **Core Models ([`backend/app/db/models/`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/db/models/__init__.py)):**
  - `User` (`UserRole`: `user`, `editor`, `admin`), `RefreshToken`, `PasskeyCredential`, `UserApiKey`, `RoleChange`
  - `Category`, `Content` (`ContentStatus`: `draft`, `pending_review`, `approved`, `published`, `rejected`, `archived`), `ContentTag`, `ContentVersion`
  - `Approval` (`ApprovalStatus`: `pending`, `approved`, `rejected`)
  - `Document` (tracks `index_status`, `index_stage`, `index_progress`, `chunks_done`, `chunks_total`, `index_timings`, `index_error`)
  - `DocumentChunk` (`embedding` stored as `JSON().with_variant(Vector(768), "postgresql")`, HNSW index `ix_document_chunks_embedding_hnsw`, generated `search_tsv` GIN index `ix_document_chunks_search_tsv`, and unique constraint `uq_document_chunks_doc_idx` on `(document_id, chunk_index)`)
  - `QAHistory`, `Notification`, `NotificationPreference`, `ActivityLog`

---

## 5. Storage Architecture

- **Knowledge Documents ([`backend/app/services/storage_backend.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/services/storage_backend.py)):**
  - Validated on upload (extension, MIME type, size, magic bytes), encrypted client/server-side with Fernet (`AICMSENC1:` prefix via `core/crypto.py`), and stored in the private `knowledge-uploads` Supabase Storage bucket (`{owner_id}/{document_id}/{uuid}.bin`).
- **Article Covers ([`backend/app/services/cover_storage.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/services/cover_storage.py), [`cover_processing.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/services/cover_processing.py)):**
  - Processed via Pillow into responsive WebP variants (`400w`, `800w`, `1200w`) plus a tiny blur placeholder, uploaded to the public `covers` Supabase Storage bucket via the service-role key.

---

## 6. Document Indexing & Hybrid RAG Pipeline

### Two-Phase Resumable Indexing ([`knowledge_service.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/services/knowledge_service.py))

```mermaid
flowchart LR
    Upload["Upload + Fernet Encrypt"] --> Download["Download & Decrypt"]
    Download --> Extract["Async Extract (ProcessPoolExecutor for PDF > 30p)"]
    Extract --> Chunk["Chunking (1350 chars, 100 overlap, dedup + junk filter)"]
    Chunk --> Save1["Phase 1: Bulk Insert Chunks (150/batch, ON CONFLICT DO NOTHING)"]
    Save1 -->|"Status: indexing_embeddings (Keyword Searchable)"| Embed["Phase 2: Concurrent Batch Embed (100/batch, Semaphore(5), TokenBucket)"]
    Embed --> Save2["Bulk Update vector(768) (150/batch, 3x retry, 30s timeout)"]
    Save2 -->|"Status: indexed (100%)"| Ready["Full Hybrid Search Ready"]
```

- **Resiliency & Recovery:**
  - Bounded to 2 concurrent indexing jobs (`asyncio.Semaphore(2)`) with a `180s` hard per-document timeout.
  - Any exception, timeout, or cancellation rolls back the DB session first (`await self.db.rollback()`) and records `index_status="failed"` + `index_error`.
  - Startup and a 5-minute background loop in [`main.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/main.py) run `sweep_stale_indexing_jobs` (>10 minutes stuck → `failed` with `"interrupted, please reindex"`).
  - Reindexing an interrupted `indexing_embeddings` document skips extraction/chunking and embeds only `embedding IS NULL` chunks.

### Hybrid Retrieval & Grounded Q&A ([`chunk_repo.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/repositories/chunk_repo.py), [`thresholds.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/ai/thresholds.py))
- Combines **pgvector cosine similarity** (HNSW) and **Postgres `tsvector` BM25/rank** (or in-memory SQLite FTS5 in tests) using **Reciprocal Rank Fusion (RRF)** (`1 / (60 + rank)`).
- Applies visibility filtering (`public`, `staff`, or `private` owner-only) and per-surface `CALIBRATED_THRESHOLDS` (`knowledge` `medium=0.0155`, `high=0.024`).
- Calls Gemini structured generation (`RagAnswer`) with passage validation (`grounding.py`) and returns page-level citations, or refuses cleanly when context is insufficient.

---

## 7. API Endpoints (`/api/v1`)

| Router | Prefix / Scope | Purpose |
|---|---|---|
| `auth` | `/auth` | Register, login, refresh, logout, WebAuthn passkeys, API keys |
| `admin` | `/admin` | User management, role updates, system/admin controls |
| `dashboard` | `/dashboard` | Role-aware metrics and workflow summaries |
| `content` | `/content` | Article CRUD, versioning, submit/publish/unpublish, cover uploads |
| `categories` | `/categories` | Category listing and management |
| `ai_assist` | `/ai` | AI drafting, summarization, rewriting, title/tag suggestions |
| `approvals` | `/approvals` | Editor review queue (approve/reject with reason) |
| `activity` | `/activity` | Audit trail of content, approval, and knowledge actions |
| `knowledge` | `/knowledge` | Document upload, indexing status/progress, reindex, delete, grounded Q&A (REST + SSE) |
| `notifications` | `/notifications` | In-app notifications, unread counts, retention & preferences |
| `public` | `/public` | Landing feed, published articles, search, category/tag feeds, scoped article Q&A, TTS audio |
| `health` | `/health` | Startup & DB/pgvector health checks |

---

## 8. Frontend Route Groups

- **`(public)`:** `/` (Landing page with `Footer`), `/articles`, `/articles/[slug]` (reader view + Table of Contents + Scoped RAG Q&A), `/category/[slug]`, `/tag/[tag]`, `/search`.
- **`(auth)`:** `/login`, `/register` (email/password + passkey support).
- **`(dashboard)`:** `/dashboard`, `/content` (clickable article rows routing to `/articles/[slug]` for published or `/content/[id]` for drafts), `/content/[id]` (TipTap editor + AI assist + cover upload), `/all-articles`, `/approvals`, `/knowledge` (upload, live indexing progress bar, document-scoped RAG chat), `/activity`, `/notifications`, `/settings/notifications`, `/admin/users`.

---

## 9. Running & Testing

```powershell
# Backend (from backend/)
uv run alembic upgrade head
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000

# Backend Tests (isolated in-memory SQLite + local mock storage)
$env:GOOGLE_API_KEY="mock"
uv run pytest -q

# Frontend (from frontend/)
npm run dev      # http://localhost:3000
npm run build    # Production build
npx tsc --noEmit # TypeScript check
```
