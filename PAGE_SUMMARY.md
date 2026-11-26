# AI-Native Journal — Page-by-Page Summary

A human-governed, AI-assisted publishing platform and knowledge library built with **Next.js 15** (App Router, Turbopack), **React 19**, **TypeScript**, **Tailwind CSS v4**, **TanStack Query**, **TipTap**, **FastAPI**, **SQLAlchemy 2.0 Async**, and **Google ADK** (`google-adk`).

---

## 1. Global Application Shell & Shared Infrastructure

- **Root Layout (`frontend/src/app/layout.tsx`)**
  - Loads `Plus Jakarta Sans` (`--font-sans`), configures `QueryClient` (`staleTime: 30_000`, `gcTime: 300_000`, `refetchOnWindowFocus: false`, `retry: 1`), and wraps the app in `AuthProvider`.
  - Mounts `NetworkWorldBackground` (`z-index: -1`) and the floating `ChatWidget` (`Library Assistant`) once at the root so both persist across navigation.
- **Theme & Global Styles (`frontend/src/app/globals.css`)**
  - **White & Espresso Brown** editorial palette via Tailwind v4 `@theme` (`--color-brand-50: #faf6f2` through `--color-brand-900: #2b180c`, primary `#6f4222`, hover `#543118`, chestnut `#8c5832`) on a `#ffffff` canvas with `#171717` ink.
  - Global scrollbar hiding (`html, body, *` with `scrollbar-width: none` and `::-webkit-scrollbar { display: none }`) while preserving wheel, trackpad, touch, and keyboard scrolling, plus a `.scrollbar-visible` opt-in utility and `.scroll-hidden` / `.no-page-scroll` route utilities.
  - Shared `ScrollFade` component (`frontend/src/components/ui/ScrollFade.tsx`) providing `16px` top/bottom white-to-transparent edge fades, `overscroll-contain`, `tabIndex={0}`, `role="region"`, and `aria-label`.
  - Shared `BrandLogo` (`frontend/src/components/ui/BrandLogo.tsx`) rendering `frontend/public/logo.webp` (`256×256` brown ribbon mark) and white SVG variant.
- **Floating Library Assistant (`frontend/src/components/chat/`)**
  - `ChatWidget.tsx` lazy-loads `ChatPanel.tsx` via `next/dynamic` (`ssr: false` with `ChatPanelSkeleton`), hidden on `/login`, `/register`, `/knowledge`, and `/content/`.
  - `useChat.ts` persists state in `sessionStorage`, detects `/articles/[slug]` for per-article scoping, and sends `role` (`visitor` | `user` | `editor` | `admin`) and `current_route` to `POST /api/v1/public/chat`.
  - `ChatPanel.tsx`, `ChatMessage.tsx`, `CitationChips.tsx`, and `ChatInput.tsx` provide `14px` safe-markdown bubbles, `[1]` inline citation links, KB topic badges (`Guide topics` for `product_help`), role-filtered navigation `actions`, follow-up `suggestions`, `"Take a quick tour"` 4-step walkthrough, `field-sizing: content` auto-grow with IME-safe `Enter` submit, `"Scroll to latest"` pill, Copy, and thumbs feedback.

---

## 2. Public Pages (`frontend/src/app/(public)/`)

Shared layout: `(public)/layout.tsx` renders `HeaderNav` (sticky `h-16` bar with `Home`, `Articles`, `⌘K` search overlay, and role-aware auth controls), `<main>`, and `Footer` (automatically hidden on `/articles`).

### `/` — Public Landing Page
- **Files:** `frontend/src/app/(public)/page.tsx`, `frontend/src/components/landing/LandingClient.tsx`, `Hero3DBackground.tsx`
- **Data:** Server-fetched via `fetchPublicLanding()` (`GET /api/v1/public/landing`).
- **Features:**
  - `HeroFeatured`: Displays the featured published article, quick search bar, and `Start writing` CTA.
  - `AskLibraryBox`: Inline public RAG Q&A box (`POST /api/v1/public/ask`).
  - Latest 6 articles, `CategoryTiles` with counts, `PopularList` ranked by views, and `WriteForUsSteps` explaining the TipTap + Gemini AI Draft Assist + human review workflow.

### `/articles` — All Articles Browser
- **Files:** `frontend/src/app/(public)/articles/page.tsx`, `frontend/src/components/public/ArticlesBrowserClient.tsx`, `FilterSidebar.tsx`, `SearchBar.tsx`, `ActiveFilterChips.tsx`, `ArticleGrid.tsx`, `Pagination.tsx`, `EmptyState.tsx`
- **Data:** Server-fetched via `fetchPublicArticles`, `fetchPublicCategories`, and `fetchPublicTags`, synced with URL query parameters (`q`, `category`, `tag`, `from`, `sort`, `page`).
- **Features:**
  - Fixed viewport layout (`h-[calc(100dvh-65px)] overflow-hidden` + `no-page-scroll` on `html`/`body`) so `HeaderNav`, the **"All Articles"** title block, and `SearchBar` never scroll away.
  - Two-column desktop split (`16rem` `FilterSidebar` with Category, Date Range, and searchable multi-select Tags inside `ScrollFade`, and a `results` column with a pinned Sort + Grid/List toolbar above the scrollable `ArticleGrid` + `Pagination`).
  - Mobile/tablet uses a slide-over `FilterSidebar` drawer opened from the toolbar.

### `/articles/[slug]` — Article Reader
- **Files:** `frontend/src/app/(public)/articles/[slug]/page.tsx`, `ArticleReaderClient.tsx`, `AiSummaryBox.tsx`, `AskArticlePanel.tsx`, `TableOfContents.tsx`, `ReadingProgress.tsx`, `RelatedArticles.tsx`
- **Data:** `fetchPublicArticle(slug)` (`GET /api/v1/public/articles/{slug}`).
- **Features:**
  - `ReadingProgress`: CSS scroll-driven animation (`animation-timeline: scroll(root block)`) with a `!CSS.supports("animation-timeline", "scroll()")` fallback.
  - `AiSummaryBox`: Displays pre-generated bullet summaries with on-demand translation (`POST /api/v1/public/articles/{slug}/translate-summary`).
  - `AskArticlePanel`: Scoped Q&A (`POST /api/v1/public/articles/{slug}/ask`).
  - `TableOfContents` built from headings, sanitized `body_html` rendering, `RelatedArticles`, and prev/next navigation.

### `/category/[slug]` — Category Archive
- **File:** `frontend/src/app/(public)/category/[slug]/page.tsx`
- **Features:** Displays category heading, description, and a responsive 3-column grid of `ArticleCard` items filtered by category slug.

### `/tag/[tag]` — Topic Tag Archive
- **File:** `frontend/src/app/(public)/tag/[tag]/page.tsx`
- **Features:** Displays the `#tag` header and a 3-column grid of matching published `ArticleCard` items.

### `/search` — Semantic Search Page
- **File:** `frontend/src/app/(public)/search/page.tsx`
- **Features:** Server-rendered `GET` search form (`?q=...`) calling `fetchPublicArticles({ q, size: 18 })`, displaying matching published articles plus an embedded `AskLibraryBox`.

---

## 3. Authentication Pages (`frontend/src/app/(auth)/`)

Shared layout: `(auth)/layout.tsx` uses `AuthSplitLayout.tsx` — a full-height (`100%` body height, `0px` border radius) left editorial photo panel with a warm brown/dark gradient overlay, white `BrandLogo`, and glassmorphism trust card on desktop (slim `140px` banner on mobile/tablet), paired with a centered form card on the right.

### `/login` — Sign In
- **File:** `frontend/src/app/(auth)/login/page.tsx`
- **Features:** Email (`autoComplete="email"`) and password (`autoComplete="current-password"`) form calling `useAuth().login()` (`POST /api/v1/auth/login`), storing the `PyJWT` access token in `localStorage` (`aicms_token`) and redirecting to `/dashboard`.

### `/register` — Create Author Account
- **File:** `frontend/src/app/(auth)/register/page.tsx`
- **Features:** Public self-registration for `user` (Author) accounts (`POST /api/v1/auth/register`) with Full Name, Email, and Password (8+ chars), redirecting to `/login` on success.

---

## 4. Workspace & Admin Pages (`frontend/src/app/(dashboard)/`)

Shared layout: `(dashboard)/layout.tsx` guards unauthenticated access (redirecting to `/login`), polls `pending-approvals` for reviewers, renders a responsive top bar + mobile slide-over drawer, and tailors nav items by role:
- **Author (`user`):** `All Articles`, `Dashboard`, `My Articles`, `New Article`, `Knowledge Assistant`
- **Editor (`editor`):** `All Articles`, `Dashboard`, `Review Queue` (with pending badge), `Articles`, `Knowledge Assistant`, `Activity Log`
- **Admin (`admin`):** `Dashboard`, `Manage Content`, `Review Queue`, `Users & Roles`, `Activity Log` *(omits `All Articles` and `Knowledge Assistant` from the admin navbar)*

### `/dashboard` — Role-Aware Overview
- **File:** `frontend/src/app/(dashboard)/dashboard/page.tsx`
- **Features:** Greeting banner with role-gated `New Article` and `Review Queue (N)` buttons, 4 status metric cards (`Drafts`, `Pending Review`, `Approved`, `Published`), and a `Recent Articles` list polling every 5s.

### `/all-articles` — Workspace Library Browser
- **File:** `frontend/src/app/(dashboard)/all-articles/page.tsx`
- **Features:** Reuses `ArticlesBrowserClient` inside the authenticated workspace shell so authors and editors can browse published articles without leaving the dashboard.

### `/content` — My Articles / Manage Content
- **File:** `frontend/src/app/(dashboard)/content/page.tsx`
- **Features:** Searchable, status-filterable table (`tabIndex={0} role="region" aria-label="Articles table"`) supporting `Edit`, `Submit`, `Publish`, `Unpublish`, and `Delete` actions per role and status.

### `/content/[id]` & `/content/new` — Article Editor & Gemini AI Draft Assist
- **File:** `frontend/src/app/(dashboard)/content/[id]/page.tsx`
- **Features:**
  - Rich-text TipTap v3 (`StarterKit`) editor with `B`, `I`, `H2`, and `List` toolbar, headline input, metadata panel (Summary, Category, Tags), and rejection-reason banner when returned by an editor.
  - **Gemini AI Draft Assist** panel calling `POST /api/v1/ai/generate` (backed by Google ADK `draft_writer_agent` with `15s` timeout and fast `gemini-3.1-flash-lite` fallback chain) to populate title, summary, tags, and HTML body.
  - Lifecycle buttons: `Save Draft`, `Submit for Approval`, `Publish Live`, and `Unpublish`.

### `/approvals` — Editor Review Queue
- **File:** `frontend/src/app/(dashboard)/approvals/page.tsx`
- **Features:** Filter tabs (`pending`, `approved`, `rejected`), reviewer notes input (minimum 3 characters required for rejection), and `Approve` / `Reject` actions (`POST /api/v1/approvals/{id}/approve|reject`). Self-approval is blocked on the backend.

### `/knowledge` — AI Knowledge Assistant Workspace
- **Files:** `frontend/src/app/(dashboard)/knowledge/page.tsx`, `DocumentUploader.tsx`, `DocumentList.tsx`, `KnowledgeChat.tsx`, `SourcePanel.tsx`
- **Features:**
  - `DocumentUploader`: Upload `.pdf`, `.txt`, or `.md` files with `private`, `staff`, or `public` visibility (`POST /api/v1/knowledge/documents`).
  - `DocumentList`: Shows indexing status badges (`Pending`, `Indexing`, `Indexed`, `Failed`), document selection checkboxes for scoped Q&A, `Reindex`, and two-step `Delete` inside a `16px`-faded scroll region (`Indexed documents`).
  - `KnowledgeChat`: Multi-turn RAG chat (`POST /api/v1/knowledge/ask`) with `Scroll to latest` pill, numbered citation chips opening `SourcePanel` (`ScrollFade` slide-over), and thumbs up/down feedback (`POST /api/v1/knowledge/history/{id}/feedback`).

### `/activity` — Audit Log (Editor & Admin)
- **File:** `frontend/src/app/(dashboard)/activity/page.tsx`
- **Features:** Polled audit trail (`GET /api/v1/activity`) displaying timestamp, actor type, action, entity, and JSON details in an accessible horizontally scrollable table.

### `/admin/users` — Users & Roles (Admin Only)
- **File:** `frontend/src/app/(dashboard)/admin/users/page.tsx`
- **Features:** Create editor accounts (`POST /api/v1/admin/editors`), promote/demote users between `user` and `editor` (`PATCH /api/v1/admin/users/{id}/role`), activate/deactivate accounts (`PATCH /api/v1/admin/users/{id}/active`), and inspect role-change audit history.

---

## 5. Backend AI & Security Architecture (`backend/app/`)

- **Google ADK Agents (`backend/app/ai/adk_agents.py`)**: All LLM generation (draft writing, summary bullets, RAG Q&A, translation, intent classification, query rewriting, and product help) runs via `google-adk` `LlmAgent` + `InMemoryRunner` with `15s` timeouts and model fallback (`gemini-3.1-flash-lite` → `gemini-3.5-flash-lite` → `gemini-3.6-flash` → `gemini-3.8-flash`).
- **Product Knowledge Base (`backend/app/ai/product_kb/` & `product_kb_loader.py`)**: 11 markdown topic guides with front-matter (`title`, `topics`, `roles`, `routes`, `related`) powering `product_help` intent routing in `PublicService.chat`.
- **Auth & Sanitization (`backend/app/core/security.py`, `public_service.py`)**: Uses `PyJWT` (`pyjwt==2.15.1`) + `pwdlib` (Argon2) for authentication, `nh3` for HTML/output sanitization, `slowapi` rate limiting (`10/minute` on `/api/v1/public/chat`), and `0security` SBOM verified at **0** known OSV advisories across both frontend (`251` npm packages) and backend (`81` Python packages).
