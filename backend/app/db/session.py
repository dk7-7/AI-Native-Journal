from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()

db_url = settings.DATABASE_URL.strip()
if db_url.startswith("postgres://"):
    db_url = "postgresql+asyncpg://" + db_url[len("postgres://") :]
elif db_url.startswith("postgresql://"):
    db_url = "postgresql+asyncpg://" + db_url[len("postgresql://") :]

connect_args = {}
engine_kwargs = {"echo": False}

if "sqlite" in db_url:
    connect_args = {"check_same_thread": False}
else:
    if "supabase" in db_url or ":6543" in db_url:
        # Supabase Supavisor transaction pooler (port 6543) does not support prepared statements
        connect_args = {
            "ssl": "require",
            "statement_cache_size": 0,
            "prepared_statement_cache_size": 0,
        }
    elif db_url.startswith("postgresql") and not any(
        local_host in db_url
        for local_host in ("@localhost", "@127.0.0.1", "@db:")
    ):
        connect_args = {"ssl": "require"}

    engine_kwargs.update(
        {
            "pool_size": 10,
            "max_overflow": 20,
            "pool_pre_ping": True,
            "pool_recycle": 300,
        }
    )

engine = create_async_engine(
    db_url,
    connect_args=connect_args,
    **engine_kwargs,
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
