"""Agent factory for creating Agno agents with MCP tools.

Creates per-request MCP connections with tenant-isolated headers.
The tenant_id and member_id are verified by the agents service's
chat router (JWT + DB membership check) before reaching this factory.
"""
import datetime
import uuid
import logging

import os
from agno.agent import Agent
from agno.guardrails import PromptInjectionGuardrail
from agno.skills import Skills, LocalSkills
from agno.tools.mcp import MCPTools
from agno.tools.mcp.params import StreamableHTTPClientParams
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.providers import create_model, resolve_api_key
from app.agent.prompts import SYSTEM_PROMPT
from app.agent.db import get_agno_db
from app.agent.execution.interceptor import intercept_tool_result
from app.agent.execution.reflection import reflect_on_run
from app.config import settings
from app.auth_context import auth_token_var

logger = logging.getLogger(__name__)

async def create_agent(
    session_id: str,
    tenant_id: str,
    member_id: str,
    db: AsyncSession,
    user_id: str | None = None,
    telegram_chat_id: str | None = None,
) -> Agent:
    """Create an Agno agent with code-enforced tenant isolation.

    Args:
        session_id: Unique session identifier
        tenant_id: VERIFIED tenant ID (from DB, not from client)
        member_id: VERIFIED member ID (from DB, not from client)
        db: Database session
        user_id: Optional user ID for BYOK (Bring Your Own Key)
        telegram_chat_id: Optional Telegram chat ID. Only set for Telegram-sourced
            requests — adds TelegramTools so the LLM can send messages to the chat.

    Returns:
        Configured Agno Agent instance with tenant-isolated MCP tools

    Security:
        - tenant_id and member_id are passed via MCP headers
        - MCP server validates these against the database
        - Tools receive tenant_id from context, not as parameters
        - Agent/LLM CANNOT influence which tenant's data is accessed
    """
    # Resolve API key: user key -> system key -> None
    api_key = None
    if user_id:
        api_key = await resolve_api_key(db, uuid.UUID(user_id), settings.LLM_PROVIDER)

    # Create model using provider registry
    model = create_model(settings.LLM_PROVIDER, settings.LLM_MODEL, api_key)

    # CRITICAL: Pass verified tenant/member in MCP headers.
    # These are sourced from DB-verified membership (verify_tenant_member).
    # MCP middleware validates tenant exists in database before tools execute.
    mcp_server_params = StreamableHTTPClientParams(
        url=settings.MCP_URL,
        headers={
            "X-MCP-API-Key": settings.MCP_API_KEY,
            "X-Tenant-Id": tenant_id,
            "X-Member-Id": member_id,
            "Host": "localhost:8002",
            **({"Authorization": f"Bearer {token}"} if (token := auth_token_var.get()) else {}),
        },
        timeout=datetime.timedelta(seconds=settings.MCP_TIMEOUT_SECONDS),
    )
    mcp_tools = MCPTools(
        transport="streamable-http",
        server_params=mcp_server_params,
    )

    # Load Agno Skills from local directory
    skills_path = os.path.join(os.path.dirname(__file__), "skills")
    logger.info(f"Loading skills from {skills_path}")
    skills = Skills(loaders=[LocalSkills(skills_path)])
    logger.info(f"Skills loaded: {skills}")

    from agno.tools.telegram import TelegramTools
    from app.tools.telegram_qr import TelegramQRTools

    # Add Telegram tools only for Telegram-sourced requests
    tools = [mcp_tools]
    if telegram_chat_id and settings.TELEGRAM_BOT_TOKEN:
        tools.append(TelegramTools(
            token=settings.TELEGRAM_BOT_TOKEN,
            chat_id=telegram_chat_id,
            enable_send_message=True,
            enable_send_photo=True,
        ))
        tools.append(TelegramQRTools(chat_id=telegram_chat_id, token=settings.TELEGRAM_BOT_TOKEN))

    # NOTE: session_state still contains tenant_id for SYSTEM PROMPT context.
    # But MCP tools do NOT accept tenant_id as a parameter — isolation is code-enforced.

    # session_state carries tenant + member + user so downstream hooks can
    # fetch the right per-user scalars (keyed by authenticated user_id).
    agent = Agent(
        model=model,
        db=get_agno_db(),
        tools=tools,
        skills=skills,
        pre_hooks=[PromptInjectionGuardrail()],
        tool_hooks=[intercept_tool_result],
        post_hooks=[reflect_on_run],
        instructions=[SYSTEM_PROMPT],
        session_id=session_id,
        user_id=user_id,
        # Agno 3.x Learning subsystem: per-user memory + session context +
        # entity memory + learned knowledge + decision log, all in the same db.
        # Mode "agentic" gives the model save-memory tools so it self-curates
        # what to keep; namespace defaults to "user" → scoped to user_id.
        learning=True,
        learning_mode="agentic",
        session_state={
            "tenant_id": tenant_id,
            "member_id": member_id,
            "user_id": user_id,
        },
        # History: summary of full conversation (compaction) + last 20 turns verbatim
        add_history_to_context=True,
        num_history_runs=20,
        add_session_summary_to_context=True,
        enable_session_summaries=True,
        add_session_state_to_context=True,
        enable_agentic_state=False,
        read_chat_history=True,
        store_events=True,
        add_datetime_to_context=True,
        debug_mode=True,
    )
    # Per-request context: only `user_id` is needed now (reflection reads
    # tenant/member from session_state). Memory lives in the Learning subsystem.
    agent.context = {"user_id": user_id}
    return agent
