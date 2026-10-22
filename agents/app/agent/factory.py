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
from agno.tools.mcp import MCPTools
from agno.tools.mcp.params import StreamableHTTPClientParams
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.providers import create_model, resolve_api_key
from app.agent.prompts import build_system_prompt
from app.agent.routing import Route, route_message
from app.agent.tools.mcp_catalog import resolve_tool_list_async
from app.agent.db import get_agno_db
from app.agent.execution.interceptor import intercept_tool_result
from app.agent.execution.reflection import reflect_on_run
from app.config import settings
from app.auth_context import auth_token_var

logger = logging.getLogger(__name__)


def _attach_memory_context(
    user_id: str | None,
    tenant_id: str,
    member_id: str,
) -> dict:
    """Build the per-request cortexmem context.

    Adds MemoryManager (Qdrant + OpenAI embedder) and UserProfileStore
    (Postgres JSONB blob) into agent.context so reflection / interceptor /
    loop can write notes, ingest ghosts, and render personalized facts.

    Both helpers are lru_cache singletons — first call may ping Qdrant/OpenAI
    to warm caches; subsequent calls are O(1). If OPENAI_API_KEY is missing,
    MemoryManager is None and the loop runs in pure-Agno mode.
    """
    ctx: dict = {
        "tenant_id": tenant_id,
        "member_id": member_id,
        "user_id": user_id,
    }
    try:
        from app.agent.memory.setup import get_llm_extractor, get_memory_manager, get_profile_store

        ctx["memory_manager"] = get_memory_manager()
        ctx["profile_store"] = get_profile_store()
        ctx["llm_extractor"] = get_llm_extractor()
    except Exception as exc:
        # Hot path: cortexmem unavailability must NEVER block chat.
        # Run reflection/interceptor without memory side-effects.
        logger.warning(
            "cortexmem context unavailable, continuing without memory: %s", exc
        )
        ctx.setdefault("memory_manager", None)
        ctx.setdefault("profile_store", None)
        ctx.setdefault("llm_extractor", None)
    return ctx

async def create_agent(
    session_id: str,
    tenant_id: str,
    member_id: str,
    db: AsyncSession,
    user_id: str | None = None,
    telegram_chat_id: str | None = None,
    route: Route | None = None,
    user_message: str | None = None,
    member_name: str | None = None,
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
        member_name: Display name of the member the request comes from. It
            tells the model who "created" the record, so it stops asking
            the user who is creating the expense.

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

    # Route the request in code: the winning module decides which tools
    # are exposed and which operating rules are injected. Without a route
    # (legacy callers) the message is routed here instead.
    if route is None:
        route = route_message(user_message or "")

    # CRITICAL: Pass verified tenant/member in MCP headers.
    # These are sourced from DB-verified membership (verify_tenant_member).
    # MCP middleware validates tenant exists in database before tools execute.
    mcp_server_params = StreamableHTTPClientParams(
        url=settings.MCP_URL,
        headers={
            "X-MCP-API-Key": settings.MCP_API_KEY,
            "X-Tenant-Id": tenant_id,
            "X-Member-Id": member_id,
            **({"Authorization": f"Bearer {token}"} if (token := auth_token_var.get()) else {}),
        },
        timeout=datetime.timedelta(seconds=settings.MCP_TIMEOUT_SECONDS),
    )
    # Only the tools of the routed module are exposed. The full MCP tool
    # list (56 tools, ~7.1k tokens of schemas) was sent to the model on
    # every turn, which made the model pick wrong and cost tokens.
    #
    # The list is intersected with what the server really offers: one
    # stale name makes agno refuse to connect, and the agent would run
    # with no tools at all.
    include_tools, _missing = await resolve_tool_list_async(route.tools)
    mcp_tools = MCPTools(
        transport="streamable-http",
        server_params=mcp_server_params,
        include_tools=include_tools or None,
    )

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
        pre_hooks=[PromptInjectionGuardrail()],
        tool_hooks=[intercept_tool_result],
        post_hooks=[reflect_on_run],
        instructions=[build_system_prompt(route.rules, tuple(route.tools), member_name)],
        session_id=session_id,
        user_id=user_id,
        # The Agno learning subsystem ran an extra LLM call per turn to
        # extract a user profile, and its own profile store is not the one
        # the memory layer reads. The memory layer (cortexmem + the
        # Postgres profile store) owns personalization, so this stays off.
        learning=False,
        session_state={
            "tenant_id": tenant_id,
            "member_id": member_id,
            "user_id": user_id,
        },
        # History: the last turns verbatim. The session summary was a
        # second LLM call on every turn and was never read by the model
        # in a useful way, so it is off.
        add_history_to_context=True,
        num_history_runs=6,
        add_session_summary_to_context=False,
        enable_session_summaries=False,
        add_session_state_to_context=True,
        enable_agentic_state=False,
        read_chat_history=True,
        store_events=True,
        add_datetime_to_context=True,
        debug_mode=False,
    )
    # Per-request context: user_id (for Learning subsystem, keyed by user) +
    # cortexmem MemoryManager + ProfileStore + LLMExtractor for reflection,
    # interceptor retry, and prompt injection. Helpers are lru_cache so the
    # factory stays cheap on subsequent calls.
    agent.context = _attach_memory_context(
        user_id=user_id,
        tenant_id=tenant_id,
        member_id=member_id,
    )
    return agent
