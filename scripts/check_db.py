import asyncio

from sqlalchemy import text

from loanlens.config import get_settings
from loanlens.db.session import make_engine


async def main():
    engine = make_engine(get_settings())
    try:
        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT 1"))
            print("Database connection successful:", result.scalar())
    except Exception as exc:
        print("Database connection failed:", repr(exc))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
