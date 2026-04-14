"""Agent factory for creating Agno agents with MCP tools."""
import uuid

from agno.agent import Agent
from agno.tools.mcp import MCPTools
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.providers import create_model, resolve_api_key
from app.agent.prompts import SYSTEM_PROMPT
from app.config import settings


async def create_agent(
    session_id: str,
    tenant_id: str,
    member_id: str,
    db: AsyncSession,
    user_id: str | None = None,
) -> Agent:
    """Create an Agno agent with MCP tools.

    Args:
        session_id: Unique session identifier
        tenant_id: Tenant ID for context
        member_id: Member ID for context
        db: Database session
        user_id: Optional user ID for BYOK (Bring Your Own Key)

    Returns:
        Configured Agno Agent instance
    """
    # Resolve API key: user key → system key → None
    api_key = None
    if user_id:
        api_key = await resolve_api_key(db, uuid.UUID(user_id), settings.LLM_PROVIDER)

    # Create model using provider registry
    model = create_model(settings.LLM_PROVIDER, settings.LLM_MODEL, api_key)

    # Create MCP tools connection (agent will auto-connect on run)
    mcp_tools = MCPTools(url=settings.MCP_URL, transport="sse")

    # Create and return agent
    return Agent(
        model=model,
        tools=[mcp_tools],
        instructions=[SYSTEM_PROMPT],
        session_id=session_id,
        session_state={"tenant_id": tenant_id, "member_id": member_id},
    )
