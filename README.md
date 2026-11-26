# AI-Native Journal

Human-governed editorial publishing platform and AI Knowledge Assistant built with **Next.js 15**, **React 19**, **TypeScript**, **Tailwind CSS v4**, **FastAPI**, **SQLAlchemy 2.0 Async**, and **Google Gemini / ADK**.

## Key Features
- **Editorial Workflow & RBAC:** `Draft → Pending Review → Approved → Published` with independent human editor review, version-bound approvals, and audit logging.
- **Cover Images:** Local or Supabase Storage with Pillow validation, EXIF/GPS stripping, 16:9 WebP (`1600w`, `800w`, `400w`) + blur placeholder, AI alt-text & cover ideas.
- **Public Reader & AI Features:** Scoped RAG article Q&A, TL;DR summary translation, and multi-language Listen audio playback (including Tamil & Hindi via gTTS).
- **Notifications:** Real-time SSE notification center, unread badge, toast alerts, `/notifications`, per-user preferences, and optional SMTP email alerts.
- **Security:** Argon2id hashing, JWT + `HttpOnly`/`SameSite` cookies + refresh token rotation, API keys, account lockout, password reset & magic links, WebAuthn passkeys, OIDC SSO, Fernet encryption at rest, CSP & security headers, and Postgres RLS policies.

## Local Development
```bash
# Backend
cd backend
uv sync
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend
cd frontend
npm install
npm run dev
```
