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
            **({"Authorization": f"Bearer {token}"} if (token := auth_token_var.get()) else {}),
        },
        timeout=datetime.timedelta(seconds=settings.MCP_TIMEOUT_SECONDS),
    )
    mcp_tools = MCPTools(
        transport="streamable-http",
        server_params=mcp_server_params,
    )

    # Inline skill content as static instructions.
    # Rationale: Agno Skills (skills=) exposes get_skill_instructions as a tool,
    # which makes the model "study" skill text via 10+ retrievals then describe
    # intent in text without ever calling mutation tools. Inlining the skill
    # body into instructions forces the model to act on what it sees upfront.
    skills_dir = os.path.join(os.path.dirname(__file__), "skills")
    skill_sections: list[str] = []

    def _strip_yaml_frontmatter(md: str) -> str:
        """Strip leading YAML frontmatter block (--- ... ---) from markdown.

        The frontmatter holds routing metadata (name, description, tools_used,
        examples) used by skill discovery. When inlined into the system prompt
        it becomes noise — keep only the body that teaches the model.
        """
        if md.startswith("---"):
            end = md.find("\n---", 3)
            if end != -1:
                # Skip closing --- line and the newline after it.
                close = md.find("\n", end + 4)
                return md[close + 1 :] if close != -1 else ""
        return md

    # Conductor first (routing), then 6 module skills ordered by pha number
    # (expense → debt → member → recurring → reporting → event).
    skill_order = (
        "courtpay-conductor",
        "module-expense",
        "module-debt",
        "module-member",
        "module-recurring",
        "module-reporting",
        "module-event",
    )
    for skill_name in skill_order:
        skill_file = os.path.join(skills_dir, skill_name, "SKILL.md")
        if os.path.isfile(skill_file):
            # Inline only the frontmatter routing metadata (name, description,
            # tools_used, examples). The body content was biasing the LLM toward
            # certain modules regardless of user intent — keep system prompt
            # + frontmatter as routing signal only.
            with open(skill_file, encoding="utf-8") as fh:
                raw = fh.read()
            # Extract frontmatter only
            if raw.startswith("---"):
                end = raw.find("\n---", 3)
                if end != -1:
                    close = raw.find("\n", end + 4)
                    frontmatter = raw[: close + 1] if close != -1 else raw[: end]
                    skill_sections.append(f"\n\n{frontmatter.strip()}")
                else:
                    pass
            else:
                pass
    logger.info(
        "Inlined %d skill frontmatters (no body, to avoid LLM bias)",
        len(skill_sections),
    )
    full_instructions = SYSTEM_PROMPT + "\n\n# SKILL FRONTMATTERS (routing signal only)\n" + "".join(skill_sections)
    logger.info(
        "Inlined %d skills into instructions (%d chars total)",
        len(skill_sections), len(full_instructions),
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
        instructions=[full_instructions],
        session_id=session_id,
        user_id=user_id,
        # Agno 3.x Learning subsystem: per-user memory + session context +
        # entity memory + learned knowledge + decision log, all in the same db.
        # `learning=True` creates a default LearningMachine with user-profile
        # and user-memory stores; namespace defaults to "user" → scoped to user_id.
        # NOTE: Agno 3.x Agent constructor accepts only `learning=` (bool|LearningMachine).
        # `learning_mode="agentic"` was removed — not in the documented kwarg list
        # (https://docs.agno.com/reference/agents/agent). The default machine provides
        # the same agentic self-curation via its MemoryManager.
        learning=True,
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
