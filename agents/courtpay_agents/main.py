"""Agent service for badminton management with tenant-isolated MCP.

AGUI is enabled with a header_provider that forwards per-request JWT tokens
to the MCP server. MCP validates the JWT and resolves tenant context,
enforcing code-based tenant isolation.
"""
import asyncio
import logging
from contextlib import asynccontextmanager

from agno.db.postgres import AsyncPostgresDb
from agno.os import AgentOS
from fastapi import FastAPI

from courtpay_agents.agent.agui.agui import AGUI
from courtpay_agents.agent.agui_factory import create_agui_agent
from courtpay_agents.agent.db import get_agno_db, verify_agno_db
from courtpay_agents.config import settings
from courtpay_agents.database import engine
from courtpay_agents.envelope import ApiEnvelopeMiddleware, install_error_handlers
from courtpay_agents.middleware import AguiAuthMiddleware

# Importing ``courtpay_agents.models`` registers every model's table
# with the ORM metadata. The models package does not re-export the
# classes — a package that re-exports its own submodules' contents
# becomes the hub every model import goes through, and the submodule
# importing back into the package closes a cycle.
from courtpay_agents.models import Base
from courtpay_agents.routers import api_keys, chat, llm_config, preferences, telegram
from courtpay_agents.telegram_bot.bot import create_telegram_bot

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(name)s | %(message)s")
logging.getLogger("agno").setLevel(logging.DEBUG)
logging.getLogger("mcp").setLevel(logging.INFO)

logger = logging.getLogger(__name__)


async def _migrate_agno_schema() -> None:
    """Run the Agno v3 schema migration (non-destructive, idempotent)."""
    # Agno v3 mandates a schema migration: the `runs` JSON blob moves to a
    # dedicated `agno_runs` table, and a few provenance columns are added.
    # MigrationManager(db).up() is non-destructive and idempotent — safe to
    # run on every boot. Required before any agent run. Also creates the
    # Learning subsystem tables (user_memories, session_context, etc.) on first
    # boot.
    from agno.db.migrations.manager import MigrationManager
    try:
        await MigrationManager(get_agno_db()).up()
        logger.info("Agno v3 schema migration complete")
    except Exception as exc:
        logger.error("Agno v3 schema migration FAILED: %s", exc, exc_info=True)
        raise


async def _run_telegram(telegram_bot) -> None:
    """Initialize and start the Telegram bot in its configured mode."""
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


async def _shutdown_telegram(telegram_bot) -> None:
    """Stop the Telegram bot and release its resources."""
    updater = getattr(telegram_bot, "updater", None)
    try:
        if settings.TELEGRAM_MODE == "polling" and updater is not None and updater.running:
            await updater.stop()
        elif settings.TELEGRAM_MODE == "webhook":
            await telegram_bot.bot.delete_webhook()
            logger.info("Telegram webhook deleted successfully")
    except Exception as e:
        logger.error("Error during Telegram bot shutdown sequence: %s", e)

    # A startup that never reached start() leaves the application initialized
    # but not running. stop() raises there ("This Application is not running!")
    # and used to abort the service; shutdown() is safe and still releases the
    # bot session, so gate the one on the flag instead of swallowing both.
    if telegram_bot.running:
        await telegram_bot.stop()
    await telegram_bot.shutdown()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Create all SQLAlchemy tables (idempotent — safe to run alongside backend).
    # Additive column changes for tables owned by the agents service live in
    # the backend alembic migrations (see 030_add_agent_skill_profile_columns).
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Verify Agno DB is healthy on startup
    await verify_agno_db()

    await _migrate_agno_schema()

    telegram_bot = create_telegram_bot()

    if telegram_bot:
        asyncio.create_task(_run_telegram(telegram_bot))

    # No nightly consolidation scheduler — agno's Learning subsystem manages
    # its own curator / pruning. Only the runtime lifespan remains.

    yield

    if telegram_bot:
        await _shutdown_telegram(telegram_bot)


# Create base FastAPI app with custom routes
base_app = FastAPI(
    title=settings.APP_TITLE,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# One REST envelope for /api (the web client's surface); /agui and /health
# stay untouched. Pure ASGI so the AG-UI event stream is not buffered.
install_error_handlers(base_app)
base_app.add_middleware(ApiEnvelopeMiddleware)

# Register AGUI authentication middleware
base_app.add_middleware(AguiAuthMiddleware)

base_app.include_router(chat.router, prefix="/api")
base_app.include_router(api_keys.router, prefix="/api")
base_app.include_router(llm_config.router, prefix="/api")
base_app.include_router(preferences.router, prefix="/api")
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
