from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from courtpay.config import settings


def _engine_options() -> dict:
    """Pool options for real databases.

    SQLite (the offline test suite) does not accept a QueuePool size, and
    its in-memory variants own their connection lifecycle; only a network
    database needs the pool tuning.
    """
    if settings.DATABASE_URL.startswith("sqlite"):
        return {}
    return {
        # Validate a pooled connection before handing it out: a Postgres
        # restart otherwise surfaces as a burst of 500s until the pool
        # rolls over.
        "pool_pre_ping": True,
        "pool_size": settings.DB_POOL_SIZE,
        "max_overflow": settings.DB_MAX_OVERFLOW,
        "pool_timeout": settings.DB_POOL_TIMEOUT_SECONDS,
        "pool_recycle": settings.DB_POOL_RECYCLE_SECONDS,
    }


engine = create_async_engine(settings.DATABASE_URL, echo=False, **_engine_options())
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

PostCommitTask = Callable[[], Awaitable[None]]


async def get_db():
    async with async_session() as session:
        try:
            yield session
            await session.commit()
            post_commit_tasks = list(session.info.pop("post_commit_tasks", []))
            for task in post_commit_tasks:
                try:
                    await task()
                except Exception:
                    continue
        except Exception:
            await session.rollback()
            raise
