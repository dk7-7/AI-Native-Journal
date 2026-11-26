from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()

connect_args = {}
if "sqlite" in settings.DATABASE_URL:
    connect_args = {"check_same_thread": False}
elif "supabase" in settings.DATABASE_URL:
    # Supabase Supavisor pooler (port 6543) requires disabling prepared statement cache
    connect_args = {"ssl": "require", "statement_cache_size": 0}
elif settings.DATABASE_URL.startswith("postgresql") and not any(
    local_host in settings.DATABASE_URL
    for local_host in ("@localhost", "@127.0.0.1", "@db:")
):
    connect_args = {"ssl": "require"}

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    connect_args=connect_args,
)

async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            yield session
        finally:
            await session.close()
