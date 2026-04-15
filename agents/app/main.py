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
from agno.os.interfaces.agui import AGUI
from agno.tools.mcp import MCPTools
from agno.tools.mcp.params import StreamableHTTPClientParams
from fastapi import FastAPI

from app.agent.prompts import SYSTEM_PROMPT
from app.agent.providers import create_model
from app.auth_context import auth_token_var
from app.config import settings
from app.middleware import AguiAuthMiddleware
from app.routers import api_keys, chat
from app.telegram_bot.bot import create_telegram_bot

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(levelname)-8s %(name)s | %(message)s")
logging.getLogger("agno").setLevel(logging.INFO)
logging.getLogger("mcp").setLevel(logging.INFO)

logger = logging.getLogger(__name__)


def _mcp_header_provider() -> dict[str, str]:
    """Dynamic header provider for MCP tools.

    Called by Agno per agent run. Reads the JWT from the per-request
    context var (set by AguiAuthMiddleware) and forwards it to MCP
    as an Authorization header. MCP validates the JWT and resolves
    tenant membership from it.
    """
    headers = {
        "X-MCP-API-Key": settings.MCP_API_KEY,
        "Host": "localhost:8002",
    }
    token = auth_token_var.get()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _create_agui_agent() -> Agent:
    """Create the shared AGUI agent with dynamic header support.

    Uses header_provider to forward per-request JWT tokens to MCP.
    MCP creates a new session per agent run with the dynamic headers,
    ensuring tenant isolation even with a shared agent.
    """
    model = create_model(settings.LLM_PROVIDER, settings.LLM_MODEL)
    mcp_server_params = StreamableHTTPClientParams(
        url=settings.MCP_URL,
        headers={
            "X-MCP-API-Key": settings.MCP_API_KEY,
            "Host": "localhost:8002",
        },
        timeout=datetime.timedelta(seconds=30),
    )
    mcp_tools = MCPTools(
        transport="streamable-http",
        server_params=mcp_server_params,
        header_provider=_mcp_header_provider,
    )

    return Agent(
        name="badminton-assistant",
        model=model,
        tools=[mcp_tools],
        instructions=[SYSTEM_PROMPT],
        description="Tro ly quan ly chi phi cau long",
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    telegram_bot = create_telegram_bot()

    if telegram_bot:
        async def run_telegram():
            await telegram_bot.initialize()
            await telegram_bot.start()
            await telegram_bot.updater.start_polling()

        asyncio.create_task(run_telegram())

    yield

    if telegram_bot:
        await telegram_bot.updater.stop()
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


@base_app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "agents"}


# Create AgentOS with AGUI interface.
# The agent uses header_provider to forward per-request JWT to MCP.
# MCP validates JWT and resolves tenant context — no shared state issues.
try:
    agent = _create_agui_agent()
    agent_db = AsyncPostgresDb(db_url=settings.DATABASE_URL)
    agent_os = AgentOS(
        name="badminton-agent-os",
        db=agent_db,
        agents=[agent],
        interfaces=[AGUI(agent=agent)],
        base_app=base_app,
        cors_allowed_origins=["http://localhost:3000", "http://localhost:8000"],
    )
    app = agent_os.get_app()
except Exception as e:
    logger.warning("Failed to create AGUI agent (falling back to base_app): %s", e)
    app = base_app
