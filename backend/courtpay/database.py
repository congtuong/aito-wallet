from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from courtpay.config import settings

engine = create_async_engine(settings.DATABASE_URL, echo=False)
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
