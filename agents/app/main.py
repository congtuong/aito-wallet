"""Agent service with AGUI interface for CopilotKit integration."""
import asyncio
from contextlib import asynccontextmanager

from agno.agent import Agent
from agno.os import AgentOS
from agno.os.interfaces.agui import AGUI
from agno.tools.mcp import MCPTools
from fastapi import FastAPI

from app.agent.prompts import SYSTEM_PROMPT
from app.agent.providers import create_model
from app.config import settings
from app.routers import sessions, api_keys
from app.telegram_bot.bot import create_telegram_bot


def create_agno_agent() -> Agent:
    """Create the main Agno agent with MCP tools.

    Returns:
        Configured Agno Agent instance
    """
    model = create_model(settings.LLM_PROVIDER, settings.LLM_MODEL)
    mcp_tools = MCPTools(url=settings.MCP_URL, transport="sse")

    return Agent(
        name="badminton-assistant",
        model=model,
        tools=[mcp_tools],
        instructions=[SYSTEM_PROMPT],
        description="Trợ lý quản lý chi phí cầu lông - kiểm tra số dư, tạo chi phí, chuyển tiền, báo cáo công nợ.",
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

base_app.include_router(sessions.router, prefix="/api")
base_app.include_router(api_keys.router, prefix="/api")


@base_app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "agents"}


# Create Agno agent
agent = create_agno_agent()

# Create AgentOS with AGUI interface, using our base_app
agent_os = AgentOS(
    name="badminton-agent-os",
    agents=[agent],
    interfaces=[AGUI(agent=agent)],
    base_app=base_app,
    cors_allowed_origins=["http://localhost:3000", "http://localhost:8000"],
)

# Get the final FastAPI app with both custom routes and AGUI endpoints
app = agent_os.get_app()
