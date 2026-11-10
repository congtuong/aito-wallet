"""Factory for AGUI requests with verified tenant context."""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from typing import Any

from ag_ui.core import RunAgentInput
from agno.agent.agent import Agent
from fastapi import HTTPException, Request

from courtpay_agents.agent.factory import create_agent
from courtpay_agents.agent.agui.auth import AuthUser
from courtpay_agents.agent.routing import (
    Route,
    is_lookup,
    module_rules,
    module_tools,
    route_message,
)
from courtpay_agents.agent.session import get_or_create_session
from courtpay_agents.auth import verify_tenant_member
from courtpay_agents.config import settings
from courtpay_agents.database import async_session_maker

logger = logging.getLogger(__name__)


# Per-session Agno Agent cache. CopilotKit re-enters `create_agui_agent` for every
# chat message; rebuilding the Agent (MCP HTTP reconnect + model client init +
# skills scan + Agent constructor) costs hundreds of ms and makes the UX feel
# sluggish. Agno's `Agent` is designed for cross-request reuse — internal state
# is keyed on `session_id`/`user_id` and the MCP transport pools handles cheaply.
#
# Key tuple:
#     (session_id, telegram_chat_id or "", user_id or "", LLM_PROVIDER,
# LLM_MODEL, MCP_URL)
# `telegram_chat_id` differs between channels, so the same member starting a new
# Telegram conversation gets its own cache entry. `LLM_*`/`MCP_URL` defensively
# re-key on backend reconfig (changing config should not poison prior builds).
#
# TTL bounds the staleness of the per-request Authorization header that the factory
# embeds into MCPTools at init. 5 minutes covers normal chat bursts and bounds
# memory.
_AGENT_CACHE_TTL_SECONDS = 300.0
_AGENT_CACHE: dict[tuple, tuple[float, str, Agent]] = {}
_AGENT_LOCKS: dict[tuple, asyncio.Lock] = {}

# The module of the last turn, per session. A confirmation ("ok thêm đi")
# carries no keyword of its own, so the router keeps the module of the
# turn it confirms — without that the assistant loses the write tools
# exactly when the user says "go ahead".
_LAST_MODULE: dict[str, str] = {}


def _cache_key(
    *,
    session_id: str,
    telegram_chat_id: str | None,
    user_id: str | None,
    module: str | None,
) -> tuple:
    # The module is part of the key: the agent exposes only the tools of
    # the routed module, so a turn that routes elsewhere needs its own
    # agent instance.
    return (
        session_id,
        telegram_chat_id or "",
        user_id or "",
        module or "",
        settings.LLM_PROVIDER,
        settings.LLM_MODEL,
        settings.MCP_URL,
    )


def invalidate_user_agent_cache(user_id: str) -> None:
    """Drop cached agents for a user after their BYOK key changes."""
    uid = str(user_id)
    for key in list(_AGENT_CACHE):
        if key[2] == uid:
            _AGENT_CACHE.pop(key, None)


def _lock_for(key: tuple) -> asyncio.Lock:
    lock = _AGENT_LOCKS.get(key)
    if lock is None:
        lock = _AGENT_LOCKS[key] = asyncio.Lock()
    return lock


def _housekeep_cache(now: float) -> None:
    """Drop expired entries to keep memory bounded under load."""
    if not _AGENT_CACHE:
        return
    expired = [k for k, (built_at, _, _) in _AGENT_CACHE.items() if now - built_at > _AGENT_CACHE_TTL_SECONDS]
    for k in expired:
        _AGENT_CACHE.pop(k, None)
        # Locks for removed keys are harmless; leave in place.


def _content_part_text(part: Any) -> str:
    """The text of one part of a multi-part message."""
    if isinstance(part, dict):
        return part.get("text", "")
    return getattr(part, "text", "") or ""


def _text_from_content_parts(content: list) -> str:
    """The joined text of a multi-part user message.

    The parts arrive as pydantic models (TextPart/ImagePart), not
    as dicts: a message with an image used to route as an empty
    message, so the image request fell back to the read-only
    tools and the assistant could only answer in text.
    """
    parts: list[str] = []
    for part in content:
        text = _content_part_text(part)
        if isinstance(text, str) and text:
            parts.append(text)
    return "".join(parts).strip()


def _message_content_text(content: Any) -> str:
    """The text of a message content payload."""
    if isinstance(content, str):
        return content if content.strip() else ""
    if isinstance(content, list):
        return _text_from_content_parts(content)
    return ""


def _latest_user_message(run_input: RunAgentInput) -> str:
    """The text of the newest user message in the run input."""
    messages = getattr(run_input, "messages", None) or []
    for message in reversed(messages):
        role = getattr(message, "role", None)
        if role != "user":
            continue
        text = _message_content_text(getattr(message, "content", None))
        if text:
            return text
    return ""


def _continued_route(previous_module: str) -> Route | None:
    """The route that continues the previous turn's module."""
    if previous_module:
        # The previous module is a module name, not a message:
        # take its tools and rules from the skill files. Routing
        # the name as if it were a message only worked by
        # accident (the name contains a keyword of its own
        # module) and left every other module with the read-only
        # fallback tools.
        return Route(
            module=previous_module,
            tools=module_tools().get(previous_module, ()),
            rules=module_rules().get(previous_module, ""),
            confidence="continued",
        )
    return None


def _remember_route_module(session_id: str, route: Route) -> None:
    """Remember the module of this turn for the next one.

    The module is remembered even when it is "no module", so a confirmation
    never inherits the module of an older turn.
    """
    _LAST_MODULE[session_id] = route.module or ""


def _resolve_route_for_session(session_id: str, message: str) -> Route:
    """Route the current message and remember the module for the next turn.

    A message the router cannot place continues the conversation: keep the
    module of the turn it belongs to, so a follow-up ("cầu chia đều cho
    Alice, Bob…") keeps the write tools of the module it is answering.
    Without a previous module there is nothing to continue and the read-only
    fallback applies.
    """
    route = route_message(message)
    previous_module = _LAST_MODULE.get(session_id, "")
    if route.module is None and previous_module and not is_lookup(message):
        continued = _continued_route(previous_module)
        if continued is not None:
            route = continued
    _remember_route_module(session_id, route)
    logger.info(
        "AGUI route: module=%s confidence=%s tools=%d message=%r",
        route.module,
        route.confidence,
        len(route.tools),
        message[:80],
    )
    return route


def _cached_agent_for_key(
    key: tuple,
    tenant_id: str,
    now: float,
    *,
    pop_stale: bool,
) -> Agent | None:
    """Return a live cached agent for `key`, if one is cached and still usable."""
    cached = _AGENT_CACHE.get(key)
    if cached is None:
        return None
    built_at, cached_tenant_id, agent = cached
    # session_id is member-scoped via get_or_create_session, but a
    # defense-in-depth check on mismatch.
    if cached_tenant_id == tenant_id and now - built_at <= _AGENT_CACHE_TTL_SECONDS:
        return agent
    if pop_stale:
        # Stale or mismatch — drop and fall through to a rebuild.
        _AGENT_CACHE.pop(key, None)
    return None


def _exposed_tool_names(agent: Agent) -> list[str]:
    """The names of the tools exposed by the agent."""
    exposed: list[str] = []
    for tool in getattr(agent, "tools", []) or []:
        for name in (getattr(tool, "functions", {}) or {}):
            exposed.append(name)
    return exposed


def _log_exposed_tools(agent: Agent) -> None:
    """Log the tool names exposed by the freshly built agent."""
    try:
        exposed = _exposed_tool_names(agent)
        logger.info("AGUI exposed tools (%d): %s", len(exposed), ", ".join(exposed))
    except Exception:  # noqa: BLE001
        pass


def _tenant_id_from_state(state: Any) -> Any:
    """The tenant id carried by the AGUI state."""
    if isinstance(state, dict):
        return state.get("tenant_id") or state.get("tenantId")
    return getattr(state, "tenant_id", None) or getattr(state, "tenantId", None)


def _extract_tenant_id(run_input: RunAgentInput, request: Request) -> str:
    """Resolve the active tenant from AGUI state first, then query params."""
    state = run_input.state

    tenant_id: Any = _tenant_id_from_state(state)

    if tenant_id:
        return str(tenant_id)

    tenant_id = request.query_params.get("tenant_id")
    if tenant_id:
        return tenant_id

    raise HTTPException(status_code=400, detail="Missing tenant_id in AGUI state")


async def create_agui_agent(
    current_user: AuthUser,
    request: Request,
    run_input: RunAgentInput,
) -> Agent:
    """Return an Agno Agent scoped to the authenticated tenant member.

    Same chat session reuses one Agent across messages (rebuild costs hundreds
    of ms and makes the chat UX sluggish). `get_or_create_session` keeps
    session_id stable per member+channel even when CopilotKit regenerates its
    ephemeral thread_id.
    """
    tenant_id = _extract_tenant_id(run_input, request)

    async with async_session_maker() as db:
        membership = await verify_tenant_member(
            tenant_id=tenant_id,
            user={"user_id": uuid.UUID(current_user.user_id)},
            db=db,
        )

        member_id = str(membership["member_id"])
        member_name = membership.get("member_name")

        # Reuse existing session for this member (stable session affinity)
        # instead of blindly trusting CopilotKit's ephemeral thread_id
        session = await get_or_create_session(
            db=db,
            tenant_id=tenant_id,
            member_id=member_id,
            channel="agui",
        )
        await db.commit()

        session_id = str(session.id)

        # Route the message now that the session (and therefore the
        # previous turn's module) is known.
        message = _latest_user_message(run_input)
        route = _resolve_route_for_session(session_id, message)
        user_id = current_user.user_id
        # Telegram channel is only known when routing through the Telegram bot;
        # AGUI requests always have None here.
        telegram_chat_id: str | None = None
        key = _cache_key(
            session_id=session_id,
            telegram_chat_id=telegram_chat_id,
            user_id=user_id,
            module=route.module,
        )

        now = time.monotonic()
        cached_agent = _cached_agent_for_key(key, tenant_id, now, pop_stale=True)
        if cached_agent is not None:
            return cached_agent

        # Cold path: dedupe parallel requests for the same key.
        async with _lock_for(key):
            cached_agent = _cached_agent_for_key(
                key, tenant_id, time.monotonic(), pop_stale=False
            )
            if cached_agent is not None:
                return cached_agent

            agent = await create_agent(
                session_id=session_id,
                tenant_id=tenant_id,
                member_id=member_id,
                db=db,
                user_id=user_id,
                telegram_chat_id=telegram_chat_id,
                route=route,
                member_name=member_name,
            )
            _log_exposed_tools(agent)
            _AGENT_CACHE[key] = (time.monotonic(), tenant_id, agent)
            _housekeep_cache(time.monotonic())
            return agent
