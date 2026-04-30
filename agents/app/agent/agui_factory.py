"""Factory for AGUI requests with verified tenant context."""

from __future__ import annotations

import uuid
from typing import Any

from ag_ui.core import RunAgentInput
from agno.agent.agent import Agent
from fastapi import HTTPException, Request

from app.agent.factory import create_agent
from app.agent.agui.auth import AuthUser
from app.agent.session import get_or_create_session
from app.auth import verify_tenant_member
from app.database import async_session_maker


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
    """Create a fresh AGUI agent scoped to the authenticated tenant member.

    Uses get_or_create_session to maintain stable session affinity,
    so conversation history persists even if CopilotKit generates
    a new thread_id on component remount.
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

        return await create_agent(
            session_id=str(session.id),
            tenant_id=tenant_id,
            member_id=member_id,
            db=db,
            user_id=current_user.user_id,
        )
