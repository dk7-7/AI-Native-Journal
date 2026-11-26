import asyncio

from app.db.base import Base
from app.db.session import engine
from app.main import seed_initial_data


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await seed_initial_data()
    print("Database seeded successfully.")


if __name__ == "__main__":
    asyncio.run(main())
