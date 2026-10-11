"""Factory for AGUI requests with verified tenant context."""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

from ag_ui.core import RunAgentInput
from agno.agent.agent import Agent
from fastapi import HTTPException, Request

from app.agent.factory import create_agent
from app.agent.agui.auth import AuthUser
from app.agent.session import get_or_create_session
from app.auth import verify_tenant_member
from app.config import settings
from app.database import async_session_maker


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


def _cache_key(
    *,
    session_id: str,
    telegram_chat_id: str | None,
    user_id: str | None,
) -> tuple:
    return (
        session_id,
        telegram_chat_id or "",
        user_id or "",
        settings.LLM_PROVIDER,
        settings.LLM_MODEL,
        settings.MCP_URL,
    )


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


def _extract_tenant_id(run_input: RunAgentInput, request: Request) -> str:
    """Resolve the active tenant from AGUI state first, then query params."""
    state = run_input.state

    tenant_id: Any = None
    if isinstance(state, dict):
        tenant_id = state.get("tenant_id") or state.get("tenantId")
    else:
        tenant_id = getattr(state, "tenant_id", None) or getattr(state, "tenantId", None)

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
        user_id = current_user.user_id
        # Telegram channel is only known when routing through the Telegram bot;
        # AGUI requests always have None here.
        telegram_chat_id: str | None = None
        key = _cache_key(
            session_id=session_id,
            telegram_chat_id=telegram_chat_id,
            user_id=user_id,
        )

        now = time.monotonic()
        cached = _AGENT_CACHE.get(key)
        if cached is not None:
            built_at, cached_tenant_id, agent = cached
            # session_id is member-scoped via get_or_create_session, but a
            # defense-in-depth check on mismatch.
            if cached_tenant_id == tenant_id and now - built_at <= _AGENT_CACHE_TTL_SECONDS:
                return agent
            # Stale or mismatch — drop and fall through to a rebuild.
            _AGENT_CACHE.pop(key, None)

        # Cold path: dedupe parallel requests for the same key.
        async with _lock_for(key):
            cached = _AGENT_CACHE.get(key)
            if cached is not None:
                built_at, cached_tenant_id, agent = cached
                if cached_tenant_id == tenant_id and time.monotonic() - built_at <= _AGENT_CACHE_TTL_SECONDS:
                    return agent

            agent = await create_agent(
                session_id=session_id,
                tenant_id=tenant_id,
                member_id=member_id,
                db=db,
                user_id=user_id,
                telegram_chat_id=telegram_chat_id,
            )
            _AGENT_CACHE[key] = (time.monotonic(), tenant_id, agent)
            _housekeep_cache(time.monotonic())
            return agent
