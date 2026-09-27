"""Agent service for badminton management with tenant-isolated MCP.

AGUI is enabled with a header_provider that forwards per-request JWT tokens
to the MCP server. MCP validates the JWT and resolves tenant context,
enforcing code-based tenant isolation.
"""
import asyncio
import datetime
import logging
from contextlib import asynccontextmanager

from agno.agent import Agent
from agno.db.postgres import AsyncPostgresDb
from agno.os import AgentOS
from app.agent.agui.agui import AGUI
from app.agent.agui_factory import create_agui_agent
from agno.tools.mcp import MCPTools
from agno.tools.mcp.params import StreamableHTTPClientParams
from fastapi import FastAPI


from app.auth_context import auth_token_var
from app.config import settings
from app.database import engine
from app.middleware import AguiAuthMiddleware
from app.models import *  # noqa: F401, F403 — ensure all models registered
from app.models.base import Base
from app.routers import api_keys, chat, profile, telegram
from app.telegram_bot.bot import create_telegram_bot
from app.agent.db import verify_agno_db, get_agno_db
from app.agent.memory.setup import get_memory_manager

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(name)s | %(message)s")
logging.getLogger("agno").setLevel(logging.DEBUG)
logging.getLogger("mcp").setLevel(logging.INFO)

logger = logging.getLogger(__name__)


async def ensure_agent_session_columns() -> None:
    """Backfill additive AgentSession columns for existing databases."""
    statements_by_dialect = {
        "postgresql": [
            "ALTER TABLE agent_sessions ADD COLUMN IF NOT EXISTS external_session_key TEXT",
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_sessions_external_session_scope ON agent_sessions (tenant_id, channel, external_session_key)",
            "CREATE INDEX IF NOT EXISTS ix_agent_sessions_external_session_key ON agent_sessions (external_session_key)",
        ],
        "sqlite": [
            "ALTER TABLE agent_sessions ADD COLUMN external_session_key TEXT",
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_agent_sessions_external_session_scope ON agent_sessions (tenant_id, channel, external_session_key)",
            "CREATE INDEX IF NOT EXISTS ix_agent_sessions_external_session_key ON agent_sessions (external_session_key)",
        ],
    }

    async with engine.begin() as conn:
        dialect = conn.dialect.name
        statements = statements_by_dialect.get(dialect, statements_by_dialect["postgresql"])
        for statement in statements:
            try:
                await conn.exec_driver_sql(statement)
            except Exception as exc:
                message = str(exc).lower()
                if dialect == "sqlite" and (
                    "duplicate column name" in message or "already exists" in message
                ):
                    continue
                raise


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Create all SQLAlchemy tables (idempotent — safe to run alongside backend)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await ensure_agent_session_columns()

    # Verify Agno DB is healthy on startup
    await verify_agno_db()

    # Agno v3 mandates a schema migration: the `runs` JSON blob moves to a
    # dedicated `agno_runs` table, and a few provenance columns are added.
    # MigrationManager(db).up() is non-destructive and idempotent — safe to
    # run on every boot. Required before any agent run.
    from agno.db.migrations.manager import MigrationManager
    try:
        await MigrationManager(get_agno_db()).up()
        logger.info("Agno v3 schema migration complete")
    except Exception as exc:
        logger.error("Agno v3 schema migration FAILED: %s", exc, exc_info=True)
        raise

    # Ensure CortexMem collections exist
    memory_manager = get_memory_manager()
    if memory_manager:
        try:
            await memory_manager.ensure_collections()
            logger.info("CortexMem collections ensured")
        except Exception as e:
            logger.warning("CortexMem collection setup failed (will retry lazily): %s", e)

    telegram_bot = create_telegram_bot()

    if telegram_bot:
        async def run_telegram():
            try:
                await telegram_bot.initialize()
                await telegram_bot.start()

                if settings.TELEGRAM_MODE == "polling":
                    logger.info("Starting Telegram bot in POLLING mode")
                    await telegram_bot.updater.start_polling()
                elif settings.TELEGRAM_MODE == "webhook":
                    logger.info("Starting Telegram bot in WEBHOOK mode")
                    if settings.TELEGRAM_WEBHOOK_URL:
                        await telegram_bot.bot.set_webhook(
                            url=settings.TELEGRAM_WEBHOOK_URL,
                            secret_token=settings.TELEGRAM_WEBHOOK_SECRET
                        )
                        logger.info("Telegram webhook set to: %s", settings.TELEGRAM_WEBHOOK_URL)
                    else:
                        logger.warning("Telegram mode set to WEBHOOK but TELEGRAM_WEBHOOK_URL is not configured!")
            except Exception as e:
                logger.error("Failed to initialize or start Telegram bot: %s", e)

        asyncio.create_task(run_telegram())

    # Start CortexMem nightly consolidation scheduler
    from app.agent.memory.scheduler import start_scheduler, shutdown_scheduler
    scheduler = start_scheduler()

    yield

    shutdown_scheduler()

    if telegram_bot:
        try:
            if settings.TELEGRAM_MODE == "polling" and telegram_bot.updater:
                await telegram_bot.updater.stop()
            elif settings.TELEGRAM_MODE == "webhook":
                await telegram_bot.bot.delete_webhook()
                logger.info("Telegram webhook deleted successfully")
        except Exception as e:
            logger.error("Error during Telegram bot shutdown sequence: %s", e)

        await telegram_bot.stop()
        await telegram_bot.shutdown()


# Create base FastAPI app with custom routes
base_app = FastAPI(
    title=settings.APP_TITLE,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# Register AGUI authentication middleware
base_app.add_middleware(AguiAuthMiddleware)

base_app.include_router(chat.router, prefix="/api")
base_app.include_router(api_keys.router, prefix="/api")
base_app.include_router(profile.router, prefix="/api")
base_app.include_router(telegram.router, prefix="/api")


@base_app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "agents"}


# Create AgentOS with AGUI interface.
# The agent uses header_provider to forward per-request JWT to MCP.
# MCP validates JWT and resolves tenant context — no shared state issues.
try:
    agent_db = AsyncPostgresDb(db_url=settings.DATABASE_URL)
    agent_os = AgentOS(
        name="badminton-agent-os",
        db=agent_db,
        agents=[],
        interfaces=[AGUI(agent_factory=create_agui_agent)],
        base_app=base_app,
        cors_allowed_origins=["http://localhost:3000", "http://localhost:8000", "http://localhost"],
    )
    app = agent_os.get_app()
except Exception as e:
    logger.warning("Failed to create AGUI agent (falling back to base_app): %s", e)
    app = base_app
