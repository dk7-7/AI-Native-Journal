from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AI-Native CMS"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Initial Admin Seed
    ADMIN_EMAIL: str = "admin@aicms.dev"
    ADMIN_PASSWORD: str = "Admin12345!"
    ADMIN_FULL_NAME: str = "CMS Administrator"

    # Security & JWT
    JWT_SECRET: str = Field(
        default="dev-super-secret-jwt-key-minimum-32-characters",
        validation_alias=AliasChoices("JWT_SECRET", "JWT_SECRET_KEY"),
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    JWT_PREVIOUS_SECRETS: str = ""
    ENCRYPTION_KEY: str = ""
    ENCRYPTION_PREVIOUS_KEYS: str = ""
    MAX_FAILED_LOGIN_ATTEMPTS: int = 5
    ACCOUNT_LOCKOUT_MINUTES: int = 15

    # SSO (OIDC) & Passkeys (WebAuthn)
    OIDC_CLIENT_ID: str = ""
    OIDC_CLIENT_SECRET: str = ""
    OIDC_DISCOVERY_URL: str = ""
    WEBAUTHN_RP_ID: str = "localhost"
    WEBAUTHN_RP_NAME: str = "AI-Native Journal"
    WEBAUTHN_ORIGIN: str = "http://localhost:3000"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./aicms.db"
    DATABASE_SYNC_URL: str = "sqlite:///./aicms.db"

    # Supabase
    SUPABASE_URL: str = ""
    SUPABASE_PUBLISHABLE_KEY: str = Field(
        default="",
        validation_alias=AliasChoices("SUPABASE_PUBLISHABLE_KEY", "SUPABASE_ANON_KEY", "SUPABASE_KEY"),
    )
    SUPABASE_SECRET_KEY: str = Field(
        default="",
        validation_alias=AliasChoices("SUPABASE_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY"),
    )
    SUPABASE_JWKS_URL: str = ""

    # Gemini
    GOOGLE_API_KEY: str = Field(
        default="",
        validation_alias=AliasChoices("GOOGLE_API_KEY", "GEMINI_API_KEY"),
    )
    GEMINI_MODEL: str = "gemini-3.1-flash-lite"
    GEMINI_LITE_MODEL: str = "gemini-flash-lite-latest"
    GEMINI_FALLBACK_MODEL: str = "gemini-3.1-flash-lite-preview"
    EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIM: int = 768
    ENABLE_RERANK: bool = False
    ENABLE_MULTI_QUERY: bool = False

    # AI Budgets & Kill Switches
    AI_DAILY_TOKENS_USER: int = 100_000
    AI_DAILY_TOKENS_EDITOR: int = 250_000
    AI_DAILY_TOKENS_ADMIN: int = 1_000_000
    AI_MONTHLY_BUDGET_USD: float = 50.0
    AI_DISABLED_FEATURES: str = ""

    # Observability (Langfuse)
    OBSERVABILITY_BACKEND: str = "none"  # "langfuse" | "none"
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = "https://cloud.langfuse.com"
    LANGFUSE_LOG_PRIVATE_DOCS: bool = False

    # Storage
    STORAGE_BACKEND: str = "supabase"  # "supabase" | "local" (local allowed only when ENVIRONMENT != "production")
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_MB: int = 20
    COVER_STORAGE_BACKEND: str = "supabase"
    SUPABASE_STORAGE_BUCKET: str = "covers"
    SUPABASE_KNOWLEDGE_BUCKET: str = "knowledge-uploads"
    SUPABASE_MEDIA_BUCKET: str = "media-library"

    # Notifications & Email
    EMAIL_BACKEND: str = "smtp"
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = "ainativejournal@gmail.com"
    SMTP_PASSWORD: str = "cxsz wrpx fsgr zdrn"
    EMAIL_FROM: str = "ainativejournal@gmail.com"
    FRONTEND_URL: str = "http://localhost:3000"

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def effective_storage_backend(self) -> str:
        mode = (self.STORAGE_BACKEND or "supabase").strip().lower()
        if self.is_production and mode != "supabase":
            raise RuntimeError("STORAGE_BACKEND must be 'supabase' in production.")
        return mode

    def validate_production_config(self) -> None:
        """Fail fast when production or Supabase-only mode is missing required settings."""
        if not self.is_production and self.effective_storage_backend != "supabase":
            return
        missing: List[str] = []
        if self.is_production:
            if not self.DATABASE_URL or "sqlite" in self.DATABASE_URL.lower():
                missing.append("DATABASE_URL (must be PostgreSQL, not SQLite)")
            if not self.DATABASE_SYNC_URL or "sqlite" in self.DATABASE_SYNC_URL.lower():
                missing.append("DATABASE_SYNC_URL (must be PostgreSQL)")
        if self.effective_storage_backend == "supabase":
            if not self.SUPABASE_URL.strip():
                missing.append("SUPABASE_URL")
            if not self.SUPABASE_SECRET_KEY.strip():
                missing.append("SUPABASE_SECRET_KEY")
            if not self.SUPABASE_STORAGE_BUCKET.strip():
                missing.append("SUPABASE_STORAGE_BUCKET")
            if not self.SUPABASE_KNOWLEDGE_BUCKET.strip():
                missing.append("SUPABASE_KNOWLEDGE_BUCKET")
        if missing:
            raise RuntimeError(
                "Missing or invalid required configuration: " + ", ".join(missing)
            )

    @property
    def upload_path(self) -> Path:
        if self.is_production:
            raise RuntimeError("Local UPLOAD_DIR is disabled in production.")
        p = Path(self.UPLOAD_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
