# AI-Native Journal — Application Summary & Architecture

## 1. Overview

**AI-Native Journal** is a full-stack, human-governed AI-Native Content Management System (CMS). It combines editorial authoring and multi-role approval workflows with hybrid RAG knowledge search, multimodal Media Intelligence, a confirmation-gated Multi-Agent Workflow Coordinator, centralized Gemini token/cost governance, Langfuse/local observability, and a read-only Model Context Protocol (MCP) server.

---

## 2. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Next.js 15 (App Router, Turbopack), React 19, TypeScript, Tailwind CSS v4 (White & Espresso Brown palette), TanStack Query v5, TipTap Rich Text Editor, Lucide Icons |
| **Backend API** | FastAPI, Python 3.12 (`uv`), SQLAlchemy 2.0 Async, Alembic, Pydantic v2, SlowAPI (rate limiting), `nh3` (HTML sanitization), Pillow |
| **Database & Storage** | Supabase PostgreSQL (`pgvector` 768-dim HNSW + `tsvector` GIN full-text search), Supabase Storage (`covers`, `media-library`) |
| **AI & Agents** | Google ADK, `google-genai` SDK (`gemini-3.1-flash-lite`, `gemini-3.1-flash-lite-preview`, `gemini-flash-lite-latest`, `gemini-embedding-001`), gTTS |
| **Observability & MCP** | Custom `llm_usage` telemetry + `RagTimer`, Langfuse integration, Read-only MCP Server (`stdio` + `POST /api/v1/mcp`) |
| **Deployment** | Docker (`backend/Dockerfile`, `frontend/Dockerfile`), `docker-compose.yml` |

---

## 3. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (Next.js 15 / React 19 / TanStack Query)"]
        PublicUI["Public Journal (/ , /articles, /search, Chat Widget)"]
        DashUI["Workspace (/dashboard, /content, /approvals, /media, /knowledge, /agents, /admin/users, /activity)"]
    end

    subgraph API["Backend API (FastAPI + SlowAPI + JWT/RBAC)"]
        Routers["API v1 Routers (/auth, /content, /approvals, /media, /knowledge, /agents, /public, /admin, /notifications, /mcp)"]
        Services["Domain Services (ContentService, MediaService, KnowledgeService, AgentWorkflowService, PublicService)"]
        Planner["Coordinator Planner & Multi-Step Executor (backend/app/agents/planner.py)"]
        Tools["Guarded Agent Tools (cms_tools.py: create_draft, attach_cover, submit_for_approval, publish_article)"]
        Gateway["Unified LLM Gateway (llm_gateway.py: model tiering, circuit breaker, retries, budgets, usage logging)"]
    end

    subgraph Data["Data & External Services"]
        PG[("Supabase PostgreSQL\npgvector HNSW + tsvector GIN\nAlembic 0001..0013")]
        Storage[("Supabase Storage\ncovers & media-library buckets")]
        Gemini["Google Gemini API\n(3.1-flash-lite / flash-lite-latest / embedding-001)"]
    end

    PublicUI --> Routers
    DashUI --> Routers
    Routers --> Services
    Services --> Planner
    Planner --> Tools
    Services --> Gateway
    Planner --> Gateway
    Tools --> PG
    Tools --> Storage
    Services --> PG
    Services --> Storage
    Gateway --> Gemini
    Gateway --> PG
```

---

## 4. Core Modules & Features

### 4.1 Editorial & RBAC Workflow
- **Roles:** `user` (author), `editor` (reviewer), `admin` (full governance + AI monitoring/usage + user management).
- **Lifecycle:** `draft` → `pending_review` → `approved` (or `rejected` with review notes) → `published`.
- **Self-approval prevention:** Authors cannot approve their own articles.
- **Cover Pipeline:** [`cover_processing.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/services/cover_processing.py) + [`cover_storage.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/services/cover_storage.py) validate MIME/magic bytes, strip EXIF, generate `1600w` / `800w` / `400w` WebP variants, and store them in Supabase Storage (`covers` bucket).

### 4.2 Multimodal Media Intelligence
- **Model & Migration:** [`MediaAsset`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/db/models/media.py) (`0009_media_assets.py`) with 768-dim `vector` HNSW index and generated `tsvector` GIN index.
- **Processing:** [`media_processing.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/services/media_processing.py) validates extensions/MIME/magic bytes, re-encodes images via Pillow (stripping GPS/EXIF), generates `400w` WebP thumbnails, and stores `sha256` to skip re-analyzing identical uploads.
- **Agent & OCR:** [`media_agent.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/agents/media_agent.py) downscales images to `<=1024px` and extracts structured description, category, tags, objects, visual context, OCR text, and alt text. [`extraction.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/ai/extraction.py) runs Gemini multimodal OCR on scanned PDFs and image documents.
- **Hybrid Search:** `GET /api/v1/media/search` fuses `pgvector` cosine similarity and `tsvector` full-text search via Reciprocal Rank Fusion (RRF); `GET /api/v1/media/{id}/similar` returns nearest neighbors.

### 4.3 Knowledge Base & Public Library RAG
- **Private/Staff RAG ([`knowledge_service.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/services/knowledge_service.py)):** Incremental chunk embedding (`content_hash` reuse), follow-up-only query rewriting, optional clear-margin-aware listwise reranking ([`reranker.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/ai/reranker.py)), bounded context (`<=8000` chars) & history (`4` turns, `<=300` chars), and strict grounding with passage citations. Private answers are never shared across users.
- **Public Chat & Product Help ([`public_service.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/services/public_service.py)):** Fast rule-based intent classification, canned chitchat/off-topic replies, persisted Product KB embeddings (`backend/.cache/product_kb_embeddings.json`), deterministic single-section product help, `public_answer_cache` keyed by `(normalized_question, scope, corpus_version)`, and hash-keyed translation/gTTS audio caches.

### 4.4 Multi-Step AI Agents & Confirmation Safety
- **Coordinator & Planner ([`planner.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/agents/planner.py), [`coordinator.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/agents/coordinator.py)):**
  - Decomposes multi-verb prompts (e.g. *"Write the article about Goku and add the cover image attached, then submit for review"*) into an ordered dependency graph stored on `AgentRun.plan` (`0013_agent_run_plan.py`).
  - Classifies attached files (`cover`, `source`, `analyze`) strictly from the user's typed task text — never from OCR or document contents.
- **Step Execution & Persistence Checks ([`agent_service.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/services/agent_service.py)):**
  - Executes each step in its own committed transaction, verifies persisted database rows (`Content` ownership, `cover_image_url`, `cover_image_alt`), and computes run status strictly from the plan (`succeeded`, `partial`, `awaiting_confirmation`, `blocked`, `failed`).
  - Supports **Retry failed steps** (`POST /api/v1/agents/runs/{run_id}/retry`) reusing completed drafts and accepting newly uploaded cover images.
- **Guarded Tools ([`cms_tools.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/agents/tools/cms_tools.py)):**
  - `create_draft`, `attach_cover`, `update_metadata`, `submit_for_approval`, `publish_article`, `search_articles`, `search_knowledge`, `search_media`.
  - No `delete` tool exists. State-changing actions (`submit`, `publish`, admin `approve`) create an `AgentPendingAction` (`awaiting_confirmation`, 15-minute expiry) and execute only after explicit user **Confirm** in the UI.

### 4.5 LLM Gateway, Token Optimization & Budgets
- **Unified Wrapper ([`llm_gateway.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/ai/llm_gateway.py)):**
  - Records every call to [`LLMUsage`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/app/db/models/llm_usage.py) (`0012_llm_usage.py`).
  - Applies feature-based model tiering (`lite` vs `standard`), per-attempt timeouts (`<=9s` within `20s` budget), targeted retries (429/500/503/timeouts only; never validation/safety), and a per-model circuit breaker (2 failures in 30s → open 60s).
  - Enforces role-based daily token limits (`AI_DAILY_TOKENS_USER`, `AI_DAILY_TOKENS_EDITOR`, `AI_DAILY_TOKENS_ADMIN`), monthly budget alerts (`AI_MONTHLY_BUDGET_USD`), and feature kill switches (`AI_DISABLED_FEATURES`).
- **Per-User Isolation & Admin Oversight:** Every user's agent runs, conversations (`AgentConversation`), pending actions, and live run status are strictly isolated per user (`AgentRun.user_id == current_user.id`; cross-user access returns `404`), with ADK sessions keyed by `user_id:conversation_id`. Admins have a separate read-only **All Users' Activity** tab on `/agents` backed by `/api/v1/admin/agents/*` (`monitoring`, `usage`, `runs`, `runs/{id}`), where viewing another user's run writes an audited `ActivityLog(action="agent_run_viewed")` entry.
- **Role-Based AI Agents:** Admins use only the **Admin Assistant** on `/agents`, plus **Run History** and read-only **All Users' Activity**. Authors and editors use **My Agents** and **Run History**. Admins' personal token budget counts only their own usage; the cross-user activity view is separate.
- **Dedicated Admin Assistant (`admin_assistant_agent`) & Chat UI:** The Admin Assistant is backed by `/api/v1/admin/assistant/*` (`404` for non-admins, DB-verified role on every request). Its toolset is strictly limited to `list_users`, `get_user`, `change_user_role`, `list_pending_approvals`, `approve_article`, and `reject_article` (no drafting, submit, or publish tools). The general coordinator returns `403` with `Admins use the Admin Assistant.` for admins and records the attempt as `redirected`; authors and editors receive `Only admins can do this.` for admin-style requests.
- **Admin Dashboards:** The **All Users' Activity** tab on `/agents` displays **Admin AI Monitoring** (error rates excluding `blocked`, `Blocked` count, p50/p95 latency) and **AI Usage & Cost** (tokens, estimated USD cost by feature/model, cache hit rate, retries, fallbacks, top 5 expensive requests, per-user usage).

### 4.6 Read-Only MCP Server
- [`backend/mcp_server/server.py`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/mcp_server/server.py) exposes read-only tools over `stdio` and `POST /api/v1/mcp` (`docs/MCP.md`).

---

## 5. Database Schema & Migrations

Alembic migrations in [`backend/alembic/versions/`](file:///c:/Users/dilip/Downloads/internship-CMS/backend/alembic/versions):
- `0001`–`0008`: Core users, refresh tokens, passkeys, categories, content, content tags/versions, approvals, documents, chunks (`pgvector`), QA history, notifications, activity log.
- `0009_media_assets`: `media_assets` table with `embedding vector(768)` HNSW index and `search_tsv` GIN index.
- `0010_agent_runs`: `agent_runs` table for coordinator/specialist execution tracking.
- `0011_agent_pending_actions`: `agent_pending_actions` table for confirmation-gated submit/publish/approve.
- `0012_llm_usage`: `llm_usage` table for per-call token, latency, status, and cost telemetry.
- `0013_agent_run_plan`: `agent_runs.plan` JSONB column for structured multi-step plans.

---

## 6. Repository Layout

```text
internship-CMS/
├── backend/
│   ├── alembic/versions/          # Database migrations (0001..0013)
│   ├── app/
│   │   ├── agents/                # Coordinator, planner, media_agent, knowledge_agent, cms_tools
│   │   ├── ai/                    # llm_gateway, adk_agents, gemini_client, cache, extraction, reranker, observability
│   │   ├── api/v1/                # FastAPI routers (auth, content, approvals, media, knowledge, agents, public, admin, mcp)
│   │   ├── core/                  # Config, security, crypto, errors
│   │   ├── db/models/             # SQLAlchemy 2.0 Async models
│   │   ├── repositories/          # Hybrid vector + full-text chunk retrieval
│   │   ├── schemas/               # Pydantic v2 request/response contracts
│   │   └── services/              # Business logic & background workflows
│   ├── mcp_server/                # Read-only MCP server
│   ├── scripts/                   # RAG & media evaluation scripts
│   └── tests/                     # Pytest unit & API test suites
├── frontend/
│   └── src/
│       ├── app/                   # Next.js App Router ((public), (auth), (dashboard))
│       ├── components/            # Reusable UI, TipTap editor, KnowledgeChat, layout
│       ├── lib/                   # API client, Auth context, query helpers
│       └── types/                 # TypeScript domain interfaces
└── docs/                          # Architecture, API, Security, Evaluation, and Optimization reports
```
