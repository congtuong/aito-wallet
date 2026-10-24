"""Agno database helpers for agent runtime."""

import logging
from functools import lru_cache

from agno.db.postgres import AsyncPostgresDb
from agno.db.sqlite import AsyncSqliteDb

from courtpay_agents.config import settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_agno_db():
    """Create a shared Agno DB configured for the current runtime."""
    database_url = settings.DATABASE_URL

    if database_url.startswith("sqlite"):
        return AsyncSqliteDb(db_file=database_url.removeprefix("sqlite+aiosqlite:///"))

    return AsyncPostgresDb(db_url=database_url)


async def verify_agno_db() -> bool:
    """Verify Agno DB is accessible and session table exists.

    Called on startup to catch DB issues early instead of failing silently
    during agent runs (Agno swallows all DB errors in session read/write).
    """
    db = get_agno_db()
    try:
        table = await db._get_table(table_type="sessions", create_table_if_not_found=True)
        if table is not None:
            logger.info("Agno DB session table ready: %s.%s", db.db_schema, db.session_table_name)
            return True
        else:
            logger.error("Agno DB session table could not be created")
            return False
    except Exception as e:
        logger.error("Agno DB health check FAILED: %s", e)
        return False
