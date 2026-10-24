"""Database configuration for agents service."""
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from courtpay_agents.config import settings

# Create async engine with SQLite-compatible settings
if "sqlite" in settings.DATABASE_URL.lower():
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=False,
        connect_args={"check_same_thread": False},
    )
else:
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=False,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
    )

# Create async session factory
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncSession:
    """Get database session.

    Auto-commits on clean exit (including FastAPI Depends).
    Rolls back on exception.
    Note: callers using 'break' from async for must commit manually,
    since GeneratorExit skips the commit line.
    """
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
