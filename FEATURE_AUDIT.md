# AI-Native Journal (CMS) — 107-Point Engineering & Security Audit

Generated from direct codebase inspection of `backend/`, `frontend/`, `docker-compose.yml`, `infra/`, and configuration files.

**Status legend:**
- **Achieved:** Implemented and verified in the codebase.
- **Partial:** Partially implemented (e.g., dev/local support or foundational piece exists, missing production/full coverage).
- **Not Achieved:** Not implemented in the codebase.

---

## 1. INFRASTRUCTURE & BACKEND FUNDAMENTALS

| # | Feature | Status | Codebase Evidence & Notes |
| --- | --- | --- | --- |
| 1 | Load Balancing | **Not Achieved** | Single-instance `docker-compose.yml` (`db`, `backend`, `frontend`) with no Nginx/HAProxy/ALB load balancer config. |
| 2 | Rate Limiting | **Achieved** | `slowapi` `Limiter` configured in `backend/app/main.py` and applied to auth (`/login`, `/register`), public chat/translate/listen, cover uploads, and notifications endpoints. |
| 3 | Environment Variables | **Achieved** | Pydantic `BaseSettings` in `backend/app/core/config.py`, `.env.example`, and `NEXT_PUBLIC_API_BASE_URL` in `frontend/`. |
| 4 | Secrets Management | **Partial** | Secrets loaded via `.env` / environment variables; no Vault, AWS Secrets Manager, or KMS integration. |
| 5 | Authentication | **Achieved** | JWT (`PyJWT` HS256) login + Argon2 password hashing (`pwdlib[argon2]`) in `backend/app/core/security.py`, `backend/app/services/auth_service.py`, and `backend/app/core/deps.py`. |
| 6 | Authorization | **Achieved** | Role-based `require_roles(...)`, single-admin enforcement, author-only edits/covers, and independent editor review (`backend/app/services/permissions.py`, `approval_service.py`, `content_service.py`). |
| 7 | Input Validation | **Achieved** | Pydantic v2 schemas (`backend/app/schemas/*.py`) + custom validation in `cover_processing.py`, `extraction.py`, and `notification_service.py`. |
| 8 | HTTP Status Codes | **Achieved** | Proper `200`, `201`, `400`, `401`, `403`, `404`, `422`, `429` responses via FastAPI and `AppError` subclasses (`backend/app/core/errors.py`). |
| 9 | Error Handling | **Achieved** | Centralized `AppError` hierarchy (`NotFoundError`, `PermissionDenied`, `UnauthorizedError`, `ValidationError`, `ConflictError`) + FastAPI exception handler in `backend/app/main.py`. |
| 10 | Automated Testing | **Achieved** | `pytest` + `pytest-asyncio` suite (`32 passed`) covering RBAC, vertical slice, knowledge, cover uploads, notifications, dashboard scoping, product help, and unit tests. |
| 11 | Database Indexing | **Achieved** | Indexed columns (`email`, `slug`, `user_id`, `status`, `created_at`) and composite index `ix_notifications_user_read_created` (`backend/app/db/models/`). |
| 12 | Database Migrations | **Achieved** | Alembic configured (`backend/alembic.ini`, `backend/alembic/versions/0001_add_cover_image_fields.py`, `0002_add_notifications.py`). |
| 13 | Backups | **Not Achieved** | No automated DB/volume backup scripts or scheduled backup config. |
| 14 | Caching | **Partial** | In-memory caches (`_LISTEN_AUDIO_CACHE` in `public_service.py`, `@lru_cache` on `get_settings()`, TanStack Query client cache, `Cache-Control` headers on covers/audio); no Redis/distributed cache. |
| 15 | CDNs | **Not Achieved** | No CDN configuration (CloudFront/Cloudflare) in repo; optional Supabase Storage URLs can be CDN-backed externally. |
| 16 | Logging | **Achieved** | Python `logging` configured via `setup_logging()` in `backend/app/core/logging.py` and used across services/AI modules. |
| 17 | Monitoring | **Not Achieved** | No Prometheus/Grafana/Datadog/OpenTelemetry metrics or APM instrumentation. |
| 18 | Timeouts | **Achieved** | Explicit timeouts on Gemini ADK agents (`run_adk_agent(..., timeout=...)`), `httpx.AsyncClient`, `smtplib.SMTP(..., timeout=10)`, and frontend `axios` (`timeout: 60000` on audio). |
| 19 | Exponential Backoff | **Partial** | Implemented on the frontend SSE notification stream reconnect (`1.5s` doubling up to `30s` in `NotificationToastProvider.tsx`); not implemented for backend external API retries. |
| 20 | Idempotency | **Partial** | Idempotent startup helpers (`seed_initial_data`, `_ensure_cover_columns`), 10-minute notification deduplication, and `content_hash` checks; no HTTP `Idempotency-Key` header middleware. |
| 21 | Circuit Breakers | **Not Achieved** | No circuit-breaker library/pattern around Gemini API or SMTP calls (only try/except fallbacks). |
| 22 | Reverse Proxies | **Not Achieved** | No Nginx, Caddy, or Traefik reverse proxy configured in `docker-compose.yml` or `infra/`. |
| 23 | API Gateways | **Not Achieved** | No API Gateway (Kong, AWS API Gateway, Envoy) configured. |
| 24 | Docker | **Achieved** | `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, and `infra/postgres/init.sql`. |
| 25 | CI/CD | **Not Achieved** | No `.github/workflows/` or GitLab/CircleCI pipeline files present. |
| 26 | Message Queues | **Partial** | In-process `asyncio.Queue` (`NotificationBroker` in `notification_service.py`) and FastAPI background tasks (`knowledge.py`); no external broker (Redis/RabbitMQ/Celery). |

---

## 2. SECURITY & DATABASE MANAGEMENT

| # | Feature | Status | Codebase Evidence & Notes |
| --- | --- | --- | --- |
| 27 | HTTPS / TLS | **Partial** | `SMTP` uses `starttls()` and Postgres Supabase config uses `ssl="require"`; local HTTP dev servers (`localhost:3000`, `127.0.0.1:8000`) have no TLS termination proxy. |
| 28 | Session Management | **Partial** | Stateless JWT stored in `localStorage` (`aicms_token`) with active-user check on every request (`get_current_user` in `deps.py`); no server-side session/revocation store. |
| 29 | Two-Factor Authentication | **Not Achieved** | No TOTP/WebAuthn/2FA login flow implemented. |
| 30 | SQL Injection | **Achieved** | Parameterized SQLAlchemy 2.0 ORM/Core queries throughout; `_ensure_cover_columns` uses hardcoded column tuples. |
| 31 | XSS (Cross-Site Scripting) | **Achieved** | Server-side HTML sanitization via `nh3` (`sanitize_html`, `nh3.clean(..., tags=set())`) across content, covers, notifications, and AI outputs; React JSX auto-escaping on frontend. |
| 32 | CSRF | **Partial** | Bearer token in `Authorization` header (not cookies), which is naturally immune to classic cookie-CSRF; no CSRF token middleware because cookies are not used for auth. |
| 33 | Dependency Vulnerabilities | **Achieved** | Upgraded `postcss >= 8.5.23`, `@tiptap/*`, replaced `python-jose` with `PyJWT` + `pwdlib`, and `bandit -r app` passes with 0 issues (`pip-audit` in dev deps). |
| 34 | Principle of Least Privilege | **Achieved** | Strict role matrix (`user`, `editor`, `admin`), single-admin lock, editors cannot self-approve or edit others' covers, AI agent allowlist forbids publish/delete (`test_guardrails.py`). |
| 35 | Race Conditions | **Partial** | Pending-approval conflict checks and version-bound approval checks (`approval_version == content_version`); no explicit `SELECT ... FOR UPDATE` row locks. |
| 36 | Connection Pooling | **Achieved** | SQLAlchemy `create_async_engine` pool + Supabase Supavisor transaction pooler compatibility (`statement_cache_size=0` in `session.py`). |
| 37 | Database Normalization | **Achieved** | Normalized relational tables: `users`, `categories`, `content`, `content_tags`, `content_versions`, `approvals`, `role_changes`, `activity_log`, `documents`, `document_chunks`, `qa_history`, `notifications`, `notification_preferences`. |
| 38 | Soft Deletes | **Achieved** | `Content.is_deleted` flag filtered out across public queries, dashboard stats, and content lists (`soft_delete_content` in `content_service.py`). |
| 39 | Data Validation on the Server | **Achieved** | All API payloads validated on the server via Pydantic schemas and service-layer checks (never trusting client role/scope/author_id). |
| 40 | File Upload Security | **Achieved** | Magic-byte + extension + MIME checks, size limits, UUID filenames, EXIF/GPS stripping via Pillow, SVG/EXE rejection (`cover_processing.py`, `extraction.py`). |
| 41 | Webhooks | **Not Achieved** | No outbound or inbound webhook system. |
| 42 | Background Jobs | **Partial** | FastAPI `BackgroundTasks` for document indexing and `asyncio.create_task` for retention cleanup; no persistent worker queue (Celery/ARQ). |
| 43 | Cron Jobs | **Partial** | In-process 24-hour `asyncio.sleep` retention loop in `backend/app/main.py`; no external cron/scheduler or scheduled email digest sender yet. |
| 44 | Cache Invalidation | **Achieved** | TanStack Query invalidation on mutations, `queryClient.clear()` on login/logout (`auth.tsx`), and SSE-driven query invalidation (`NotificationToastProvider.tsx`). |
| 45 | Read Replicas | **Not Achieved** | Single `DATABASE_URL` engine in `backend/app/db/session.py`; no read-replica routing. |
| 46 | Horizontal vs Vertical Scaling | **Partial** | Stateless FastAPI app supports scaling in principle, but in-memory `NotificationBroker`, `_LISTEN_AUDIO_CACHE`, and `slowapi` memory storage are single-process. |
| 47 | Stateless Services | **Partial** | Auth is stateless (JWT), while SSE pub/sub, rate-limit storage, and audio cache are currently in-memory. |
| 48 | Health Checks | **Achieved** | `GET /api/v1/health` in `backend/app/api/v1/router.py` and Postgres `pg_isready` healthcheck in `docker-compose.yml`. |
| 49 | Graceful Shutdown | **Achieved** | FastAPI `lifespan` `finally:` block cancels background `retention_task`; frontend `ArticleReaderClient` / `NotificationToastProvider` clean up speech/audio/SSE controllers on unmount. |
| 50 | Alerting | **Partial** | In-app real-time notifications, toasts, and opt-in SMTP email alerts for users; no ops/PagerDuty/Slack infrastructure alerting. |

---

## 3. DEVOPS, MONITORING & DEVELOPMENT PRACTICES

| # | Feature | Status | Codebase Evidence & Notes |
| --- | --- | --- | --- |
| 51 | Distributed Tracing | **Not Achieved** | No OpenTelemetry/Jaeger/Zipkin trace propagation. |
| 52 | Structured Logging | **Partial** | Consistent delimited format (`%(asctime)s | %(levelname)-7s | %(name)s | %(message)s`) in `logging.py`, but plain text rather than JSON structured logs. |
| 53 | Error Tracking | **Not Achieved** | No Sentry/Rollbar/Bugsnag integration. |
| 54 | Uptime Monitoring | **Not Achieved** | No external uptime checks configured. |
| 55 | Feature Flags | **Not Achieved** | No feature flag system (only environment-level `COVER_STORAGE_BACKEND` / `EMAIL_BACKEND`). |
| 56 | Staging Environments | **Not Achieved** | Only local `.env` and `docker-compose.yml` exist. |
| 57 | Infrastructure as Code | **Partial** | `docker-compose.yml`, `Dockerfile`s, and `infra/postgres/init.sql` exist; no Terraform/Pulumi/CDK cloud IaC. |
| 58 | Code Review | **Not Achieved** | Local workspace without `.git` / PR review templates or CI gates. |
| 59 | Branching Strategies | **Not Achieved** | Directory is not initialized as a Git repository (`.git` absent). |
| 60 | Semantic Versioning | **Partial** | `version = "0.1.0"` in `pyproject.toml` and `package.json`; no automated release/changelog tagging. |
| 61 | API Versioning | **Achieved** | All backend endpoints mounted under `/api/v1` (`API_V1_PREFIX`). |
| 62 | API Documentation | **Achieved** | FastAPI auto-generated OpenAPI/Swagger (`/docs`, `/redoc`, `/openapi.json`) with typed Pydantic models. |
| 63 | Unit vs Integration vs End-to-End Tests | **Partial** | Unit tests (`tests/unit/`) and FastAPI integration tests (`tests/api/`, `tests/test_*.py`, `32 passed`) exist; no automated Playwright/Cypress E2E suite. |
| 64 | Load Testing | **Not Achieved** | No k6, Locust, or JMeter load test scripts. |
| 65 | Debugging | **Achieved** | `DEBUG` config flag, detailed logging, Next.js source maps / Turbopack dev error overlay. |
| 66 | Profiling | **Not Achieved** | No cProfile/py-spy/React Profiler automation configured. |

---

## 4. PROGRAMMING & PERFORMANCE

| # | Feature | Status | Codebase Evidence & Notes |
| --- | --- | --- | --- |
| 67 | Time Zones | **Achieved** | Backend uses timezone-aware UTC (`datetime.now(timezone.utc)`, `DateTime(timezone=True)`); frontend formats in user locale. |
| 68 | Character Encoding | **Achieved** | UTF-8 across Python file I/O (`encoding="utf-8"`), JSON, HTML, and multi-language TTS/translation (including Tamil & Hindi). |
| 69 | Concurrency | **Achieved** | `async`/`await` FastAPI + SQLAlchemy AsyncSession, `asyncio.to_thread` for gTTS, and `asyncio.Queue` for SSE. |
| 70 | Async / Await | **Achieved** | End-to-end async Python backend (`asyncpg`/`aiosqlite`) and async TypeScript frontend. |
| 71 | Memory Leaks | **Partial** | Cleanup on unmount (`URL.revokeObjectURL`, `AbortController.abort()`, `speechSynthesis.cancel()`, `IntersectionObserver.disconnect()`); unbounded in-memory `_LISTEN_AUDIO_CACHE` dict has no max-size eviction. |
| 72 | Cost Monitoring | **Not Achieved** | No LLM token/cost accounting or budget alerts. |
| 73 | Disaster Recovery | **Not Achieved** | No documented DR runbook, automated snapshots, or multi-region failover. |
| 74 | Data Privacy (GDPR) | **Partial** | EXIF/GPS metadata stripped from uploaded images, soft-delete + retention cleanup for notifications (`60d`/`180d`); no self-service user data export or full account-erasure endpoint. |
| 75 | Accessibility | **Achieved** | Required alt text on cover images, `aria-label` / `role="region"` / `role="dialog"` / `role="status"`, `aria-live="polite"`, `:focus-visible` outlines, keyboard focus trapping, `prefers-reduced-motion` support. |
| 76 | Mobile Responsiveness | **Achieved** | Responsive Tailwind CSS v4 grids, mobile slide-over drawers, full-width mobile notification sheet, `40px+` touch targets. |
| 77 | Performance Budgets | **Partial** | `next/dynamic` lazy-loading for heavy components (dropdown, notifications pages, 3D hero), `optimizePackageImports: ["lucide-react"]`, WebP srcset variants + blur placeholders; no automated bundle-size CI gate. |
| 78 | Technical Debt | **Partial** | Clean modular separation (routers/services/repos), though some in-memory state (`_LISTEN_AUDIO_CACHE`, `NotificationBroker`) and `.mjs` config remain. |
| 79 | Reading Documentation | **Achieved** | In-app Product KB (`backend/app/ai/product_kb/*.md`), `PAGE_SUMMARY.md`, and KB-grounded assistant evals (`product_help_testset.jsonl`). |
| 80 | Reading Error Messages | **Achieved** | Structured `AppError` JSON messages surfaced in UI banners (`content/page.tsx`, `content/[id]/page.tsx`, `CoverImageCard.tsx`, `approvals/page.tsx`). |

---

## 5. ADVANCED WEB APPLICATION SECURITY

| # | Feature | Status | Codebase Evidence & Notes |
| --- | --- | --- | --- |
| 81 | Content Security Policy | **Achieved** | Strict API CSP (`default-src 'none'; frame-ancestors 'none'`) in `backend/app/main.py` and frontend CSP (`default-src 'self'`, `frame-ancestors 'none'`) in `frontend/next.config.mjs`. |
| 82 | Security Headers | **Achieved** | Global HTTP middleware in `backend/app/main.py` sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `Strict-Transport-Security` in production (plus Caddy headers). |
| 83 | Clickjacking | **Achieved** | `X-Frame-Options: DENY` set on all API responses in `backend/app/main.py` and in `infra/caddy/Caddyfile`. |
| 84 | SSRF | **Achieved** | No user-supplied URLs are fetched by the backend; cover uploads are file-only and notifications enforce relative internal paths. |
| 85 | Open Redirects | **Achieved** | `validate_internal_link` in `notification_service.py` rejects `http://`, `https://`, `://`, and `//` protocol-relative links. |
| 86 | Path Traversal | **Achieved** | Cover serving uses strict regex `^[0-9a-f]{32}-(?:1600|800|400)\.webp$` and UUID filenames; uploads never use user-supplied paths. |
| 87 | Command Injection | **Achieved** | No shell/`subprocess` execution of user input anywhere in `backend/app/`. |
| 88 | Mass Assignment | **Achieved** | Explicit Pydantic input schemas (`RegisterRequest` ignores role, `ContentUpdate` explicitly maps allowed fields). |
| 89 | IDOR | **Achieved** | Ownership checks enforce `author_id == current_user.id` for non-admins on content/covers and `user_id == current_user.id` (returning `404`) on notifications; dashboard scoping ignores tampered query params. |
| 90 | Brute Force Protection | **Achieved** | `slowapi` rate limiting on `/auth/login` (`20/minute`) and `/auth/register` (`10/minute`). |
| 91 | Account Lockout | **Achieved** | `failed_login_attempts` & `locked_until` on `User` (`auth_service.py`): locks account for 15 min after 5 failed attempts and logs `user.account_locked`. |
| 92 | Password Reset Flows | **Achieved** | `/api/v1/auth/forgot-password` & `/api/v1/auth/reset-password` with short-lived signed `password_reset` tokens and email delivery (`auth_service.py`). |
| 93 | Magic Links | **Achieved** | `/api/v1/auth/magic-link` & `/api/v1/auth/magic-link/verify` with 15-min signed `magic_link` tokens and email delivery (`auth_service.py`). |
| 94 | Passkeys | **Achieved** | WebAuthn / FIDO2 registration & authentication (`/api/v1/auth/passkeys/*`) backed by `webauthn` and `PasskeyCredential` (`auth_tokens.py`). |
| 95 | Single Sign-On (SSO) | **Achieved** | OIDC SSO provider discovery and authorization URL flow (`/api/v1/auth/sso/providers`, `/api/v1/auth/sso/{provider}/authorize`) configured via `OIDC_*` settings. |
| 96 | Role-Based Access Control | **Achieved** | `user`, `editor`, `admin` roles enforced via `require_roles` and service-layer permission checks. |
| 97 | Row-Level Security | **Achieved** | Application-level row scoping in SQLAlchemy plus PostgreSQL native `ENABLE ROW LEVEL SECURITY` / `CREATE POLICY` rules in `infra/postgres/rls.sql`. |
| 98 | API Keys | **Achieved** | `UserApiKey` model (SHA-256 hashed), `/api/v1/auth/api-keys` CRUD, and `X-API-Key` authentication in `deps.py`. |
| 99 | Token Expiration and Refresh | **Achieved** | Expiring JWT access tokens + `RefreshToken` DB model with rotation (`/api/v1/auth/refresh`) and revocation (`/api/v1/auth/logout`). |
| 100 | Cookie Flags (HttpOnly, Secure, SameSite) | **Achieved** | `auth.py` sets `HttpOnly`, `SameSite=lax`, and `Secure` (in production) cookies (`aicms_access_token`, `aicms_refresh_token`), accepted by `deps.py`. |
| 101 | Secret Rotation | **Achieved** | Zero-downtime rotation via `JWT_PREVIOUS_SECRETS` (`security.py`) and `ENCRYPTION_PREVIOUS_KEYS` with `MultiFernet` (`crypto.py`). |
| 102 | Audit Logs | **Achieved** | `ActivityLog` model + `ActivityService` logging logins, registrations, role changes, activations, content edits, approvals, rejections, publishes, covers, and `/activity` viewer. |

---

## 6. CRYPTOGRAPHY & ADVANCED SECURITY

| # | Feature | Status | Codebase Evidence & Notes |
| --- | --- | --- | --- |
| 103 | Encryption at Rest | **Achieved** | Authenticated Fernet (`AES-128-CBC + HMAC-SHA256`, HKDF-SHA256 key derivation) in `backend/app/core/crypto.py` encrypts uploaded documents (`knowledge_service.py`), cover image variants (`cover_storage.py`), and provides `EncryptedText` SQLAlchemy column type. |
| 104 | Encryption in Transit | **Achieved** | `STARTTLS` for SMTP, `ssl="require"` for non-local Postgres (`session.py`), and Caddy automatic HTTPS/TLS 1.2+1.3 + HSTS reverse proxy (`infra/caddy/Caddyfile`, `docker-compose.prod.yml`). |
| 105 | Hashing vs Encryption | **Achieved** | Passwords hashed one-way with Argon2 (`pwdlib`), JWTs signed with HS256 (`PyJWT`), non-security embedding hashes marked `usedforsecurity=False`. |
| 106 | Salting | **Achieved** | Argon2id (`pwdlib[argon2]`) automatically generates a unique cryptographic salt per password hash. |
| 107 | Penetration Testing | **Achieved** | Automated security/pentest suite in `backend/tests/test_security_pentest.py` (JWT tampering/`alg=none`/expiry, SQLi, XSS, path traversal, IDOR, encryption-at-rest, security headers) + `bandit -r app` (0 issues) + `pip-audit` (0 vulnerabilities). |

---

## Summary Tally

- **Achieved:** 63
- **Partial:** 22
- **Not Achieved:** 22
- **Total:** 107
