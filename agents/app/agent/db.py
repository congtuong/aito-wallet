"""Agno database helpers for agent runtime."""

from functools import lru_cache

from agno.db.postgres import AsyncPostgresDb
from agno.db.sqlite import AsyncSqliteDb

from app.config import settings


@lru_cache(maxsize=1)
def get_agno_db():
    """Create a shared Agno DB configured for the current runtime."""
    database_url = settings.DATABASE_URL

    if database_url.startswith("sqlite"):
        return AsyncSqliteDb(db_file=database_url.removeprefix("sqlite+aiosqlite:///"))

    return AsyncPostgresDb(db_url=database_url)
