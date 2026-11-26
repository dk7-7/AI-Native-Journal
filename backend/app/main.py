from contextlib import asynccontextmanager
import logging

logger = logging.getLogger("aicms.main")

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import select, text

from app.api.v1.public import limiter
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import setup_logging
from app.db.base import Base
from app.db.models import Category
from app.db.session import async_session_factory, engine
from scripts.seed_admin import seed_admin_if_missing

settings = get_settings()
setup_logging(settings.DEBUG)


async def seed_initial_data() -> None:
    await seed_admin_if_missing()
    async with async_session_factory() as db:
        seed_categories = [
            ("Technology", "technology", "Engineering, cloud, and software systems"),
            ("Artificial Intelligence", "ai", "LLMs, agents, and governance"),
            ("Design", "design", "Product and editorial design"),
            ("Architecture", "architecture", "System design and blueprints"),
        ]
        for name, slug, desc in seed_categories:
            res = await db.execute(select(Category).where(Category.slug == slug))
            if not res.scalar_one_or_none():
                db.add(Category(name=name, slug=slug, description=desc))
        await db.commit()


async def _ensure_cover_columns(conn) -> None:
    """Idempotently add cover image metadata columns for existing SQLite/Postgres DBs."""
    cols = [
        ("cover_image_width", "INTEGER"),
        ("cover_image_height", "INTEGER"),
        ("cover_image_blur", "TEXT"),
        ("cover_image_credit", "VARCHAR(120)"),
    ]
    for col_name, col_type in cols:
        try:
            await conn.execute(text(f"ALTER TABLE content ADD COLUMN {col_name} {col_type}"))
        except Exception as exc:
            logger.debug("Skipping existing column %s: %s", col_name, exc)


async def _ensure_user_security_columns(conn) -> None:
    """Idempotently add account lockout columns for existing SQLite/Postgres DBs."""
    cols = [
        ("failed_login_attempts", "INTEGER DEFAULT 0 NOT NULL"),
        ("locked_until", "TIMESTAMP"),
    ]
    for col_name, col_type in cols:
        try:
            await conn.execute(text(f"ALTER TABLE users ADD COLUMN {col_name} {col_type}"))
        except Exception as exc:
            logger.debug("Skipping existing user column %s: %s", col_name, exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    from app.services.notification_service import NotificationService

    settings.upload_path
    (settings.upload_path / "covers").mkdir(parents=True, exist_ok=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _ensure_cover_columns(conn)
        await _ensure_user_security_columns(conn)
    await seed_initial_data()

    async def _retention_loop() -> None:
        while True:
            try:
                async with async_session_factory() as db:
                    await NotificationService(db).cleanup_retention()
            except Exception as exc:
                logger.warning("Notification retention cleanup failed: %s", exc)
            await asyncio.sleep(24 * 60 * 60)

    retention_task = asyncio.create_task(_retention_loop())
    try:
        yield
    finally:
        retention_task.cancel()


def create_app() -> FastAPI:
    app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        if settings.ENVIRONMENT.lower() == "production":
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains; preload",
            )
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
