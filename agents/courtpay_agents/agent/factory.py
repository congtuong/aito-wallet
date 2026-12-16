"""Agent factory for creating Agno agents with MCP tools.

Creates per-request MCP connections with tenant-isolated headers.
The tenant_id and member_id are verified by the agents service's
chat router (JWT + DB membership check) before reaching this factory.
"""
import datetime
import logging
import uuid
from typing import Any

from agno.agent import Agent
from agno.guardrails import PromptInjectionGuardrail
from agno.tools.mcp import MCPTools
from agno.tools.mcp.params import StreamableHTTPClientParams
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.agent.db import get_agno_db
from courtpay_agents.agent.execution.interceptor import (
    intercept_tool_result,
    reset_tool_call_ledger,
)
from courtpay_agents.agent.grounding import tools_required_guard
from courtpay_agents.agent.llm.container import build_llm_config_service
from courtpay_agents.agent.llm.model_factory import LiteLLMModelFactory
from courtpay_agents.agent.prompts import build_system_prompt
from courtpay_agents.agent.routing import (
    Route,
    remember_route_module,
    route_for_session,
)
from courtpay_agents.agent.tools.mcp_catalog import resolve_tool_list_async
from courtpay_agents.auth_context import auth_token_var
from courtpay_agents.config import settings

logger = logging.getLogger(__name__)


def _default_post_hooks() -> list[Any]:
    """The run-after-turn hooks an agent gets unless the caller overrides them.

    The reflection hook lives in the execution package. It is resolved by
    name so this module does not depend on that package statically — a
    static import would put the whole execution package (and everything
    it reaches) on this module's import path.
    """
    import importlib

    module = importlib.import_module("courtpay_agents.agent.execution.reflection")
    return [module.reflect_on_run]


def _attach_memory_context(
    user_id: str | None,
    tenant_id: str,
    member_id: str,
) -> dict:
    """Build the per-request cortexmem context.

    Adds MemoryManager (Qdrant + OpenAI embedder) and UserProfileStore
    (Postgres JSONB blob) into agent.context so reflection / interceptor /
    loop can write notes, ingest ghosts, and render personalized facts.

    Both helpers are lru_cache singletons — first call may ping Qdrant and the
    embedding endpoint to warm caches; subsequent calls are O(1). Memory is
    opt-in: if MEMORY_EMBEDDING_API_KEY is missing, MemoryManager is None and
    the loop runs in pure-Agno mode.
    """
    ctx: dict = {
        "tenant_id": tenant_id,
        "member_id": member_id,
        "user_id": user_id,
    }
    try:
        from courtpay_agents.agent.memory.setup import (
            get_llm_extractor,
            get_memory_manager,
            get_profile_store,
        )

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

def _build_mcp_server_params(
    tenant_id: str,
    member_id: str,
) -> StreamableHTTPClientParams:
    """Build the MCP client params with the verified tenant/member headers."""
    # CRITICAL: Pass verified tenant/member in MCP headers.
    # These are sourced from DB-verified membership (verify_tenant_member).
    # MCP middleware validates tenant exists in database before tools execute.
    return StreamableHTTPClientParams(
        url=settings.MCP_URL,
        headers={
            # The MCP transport rejects unknown Host headers (DNS-rebinding
            # guard). The compose service is reached as ``mcp:8002``, so send
            # a loopback Host that the server's allow-list accepts.
            "Host": "localhost:8002",
            "X-MCP-API-Key": settings.MCP_API_KEY,
            "X-Tenant-Id": tenant_id,
            "X-Member-Id": member_id,
            **(
                {"Authorization": f"Bearer {token}"}
                if (token := auth_token_var.get())
                else {}
            ),
        },
        timeout=datetime.timedelta(seconds=settings.MCP_TIMEOUT_SECONDS),
    )


async def _build_mcp_tools(
    route: Route,
    server_params: StreamableHTTPClientParams,
) -> MCPTools:
    """Build the MCP tool connection restricted to the routed module's tools."""
    # Only the tools of the routed module are exposed. The full MCP tool
    # list (56 tools, ~7.1k tokens of schemas) was sent to the model on
    # every turn, which made the model pick wrong and cost tokens.
    #
    # The list is intersected with what the server really offers: one
    # stale name makes agno refuse to connect, and the agent would run
    # with no tools at all.
    include_tools, missing = await resolve_tool_list_async(route.tools)
    if not include_tools:
        # Agno reads include_tools=None as *every* tool. An empty intersection
        # (stale skill/frontmatter or an empty route) must fail closed instead
        # of widening to the full MCP catalogue, writes included.
        raise RuntimeError(
            "no MCP tool matched the routed allowlist "
            f"{route.tools!r}; missing={missing!r}"
        )
    return MCPTools(
        transport="streamable-http",
        server_params=server_params,
        include_tools=include_tools,
    )


def _build_agent_tools(mcp_tools: MCPTools, telegram_chat_id: str | None) -> list[Any]:
    """The tool list handed to the agent (MCP + optional Telegram tools)."""
    # Add Telegram tools only for Telegram-sourced requests. The
    # Telegram-specific wiring lives in ``telegram_bot.agent_tools`` so
    # this factory stays transport-agnostic.
    from courtpay_agents.telegram_bot.agent_tools import build_telegram_tools

    return [mcp_tools, *build_telegram_tools(telegram_chat_id)]


async def create_agent(
    session_id: str,
    tenant_id: str,
    member_id: str,
    db: AsyncSession,
    user_id: str | None = None,
    telegram_chat_id: str | None = None,
    route: Route | None = None,
    user_message: str | None = None,
    has_images: bool = False,
    member_name: str | None = None,
    post_hooks: list[Any] | None = None,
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
        user_message: The turn's text, used to route it when ``route`` is absent.
        has_images: True when the turn carries a photo. A picture with no
            telling caption is a bill, so routing must see it.
        member_name: Display name of the member the request comes from. It
            tells the model who "created" the record, so it stops asking
            the user who is creating the expense.
        post_hooks: Run-after-turn hooks (e.g. the reflection hook). The
            caller wires them so this module does not depend on the
            execution package that implements them.

    Returns:
        Configured Agno Agent instance with tenant-isolated MCP tools

    Security:
        - tenant_id and member_id are passed via MCP headers
        - MCP server validates these against the database
        - Tools receive tenant_id from context, not as parameters
        - Agent/LLM CANNOT influence which tenant's data is accessed
    """
    # BYOK only: the user's saved provider/config is authoritative. There is no
    # deployment-wide fallback, so a missing config raises a clear precondition
    # error instead of silently spending the operator's credentials.
    if not user_id:
        from courtpay_agents.agent.llm.domain import MissingLLMKeyError

        raise MissingLLMKeyError()
    llm_config = await build_llm_config_service(db).resolve(uuid.UUID(user_id))
    model = LiteLLMModelFactory().build(llm_config)

    # Route the request in code: the winning module decides which tools
    # are exposed and which operating rules are injected. Without a route
    # (Telegram, legacy callers) the message is routed here instead, in the
    # context of its session: a Telegram follow-up ("tổng là 630.000đ, chia
    # đều cho Alice và Bob") carries no keyword, and remembering the module
    # of the turn it answers is what keeps its write tools.
    if route is None:
        route = route_for_session(session_id, user_message or "", has_images=has_images)
    else:
        remember_route_module(session_id, route)

    # CRITICAL: Pass verified tenant/member in MCP headers.
    # These are sourced from DB-verified membership (verify_tenant_member).
    # MCP middleware validates tenant exists in database before tools execute.
    mcp_server_params = _build_mcp_server_params(tenant_id, member_id)

    mcp_tools = await _build_mcp_tools(route, mcp_server_params)

    tools = _build_agent_tools(mcp_tools, telegram_chat_id)

    # NOTE: session_state still contains tenant_id for SYSTEM PROMPT context.
    # But MCP tools do NOT accept tenant_id as a parameter — isolation is code-enforced.

    # session_state carries tenant + member + user so downstream hooks can
    # fetch the right per-user scalars (keyed by authenticated user_id).
    agent = Agent(
        model=model,
        db=get_agno_db(),
        tools=tools,
        pre_hooks=[PromptInjectionGuardrail(), reset_tool_call_ledger],
        tool_hooks=[intercept_tool_result],
        post_hooks=[
            # First, so a later hook sees the already-grounded content: a turn
            # that ran no tool cannot ship figures or availability claims.
            tools_required_guard(route.tools),
            *(post_hooks if post_hooks is not None else _default_post_hooks()),
        ],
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
        # History is six runs of text. Agno keeps photos in the session by
        # default and deep-copies them back into every later model call, so a
        # chat that sent one receipt re-sent its pixels on every turn (and a
        # browser that re-sends the thread paid for them twice). The picture
        # only has to reach the model on its own turn, so it is not persisted.
        store_media=False,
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
