"""Chat router for agent message handling."""
from datetime import datetime, timezone
from typing import Annotated

from agno.exceptions import InputCheckError
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.agent.execution.loop import prepare_chat_run
from courtpay_agents.agent.factory import create_agent
from courtpay_agents.agent.llm.domain import LLMConfigError
from courtpay_agents.agent.history import build_agno_messages_from_session
from courtpay_agents.agent.session import append_session_message, get_or_create_session
from courtpay_agents.auth import get_current_user, verify_tenant_member
from courtpay_agents.database import get_db

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatMessageRequest(BaseModel):
    """Request model for chat message."""

    tenant_id: str
    message: str
    # member_id is derived from JWT, not provided by client


class ChatMessageResponse(BaseModel):
    """Response model for chat message."""

    response: str
    session_id: str


@router.post("/message", response_model=ChatMessageResponse)
async def chat_message(
    request: ChatMessageRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: dict = Depends(get_current_user),
):
    """Send message to agent and get response.

    Args:
        request: Chat message request
        db: Database session
        user: Authenticated user from JWT

    Returns:
        Agent response with session ID
    """
    # Verify user is a member of the tenant and get member info
    membership = await verify_tenant_member(request.tenant_id, user, db)

    # Get or create session using member_id from JWT
    session = await get_or_create_session(
        db=db,
        tenant_id=request.tenant_id,
        member_id=str(membership["member_id"]),
        channel="web",
    )

    # Save user message (locked append: the history column is shared state)
    await append_session_message(
        db,
        session.id,
        {
            "role": "user",
            "content": request.message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    # Create agent. Pass the message so the factory routes it in code —
    # without it the route falls back to read-only tools and the assistant
    # cannot generate a QR or create anything.
    try:
        agent = await create_agent(
            session_id=str(session.id),
            tenant_id=request.tenant_id,
            member_id=str(membership["member_id"]),
            db=db,
            user_id=str(user["user_id"]),
            user_message=request.message,
            member_name=membership.get("member_name"),
        )
    except LLMConfigError as error:
        # Missing key, unreadable credentials, or a provider that no longer
        # exists all mean "fix your AI settings", not a server fault.
        raise HTTPException(status_code=400, detail=str(error)) from error

    # Run agent with explicit history so Agno DB failures don't erase context
    agno_messages = build_agno_messages_from_session(session.messages)

    # Code-enforced task planning: inject active task into messages
    prepared_messages, session_state, _, task_plan = await prepare_chat_run(
        agent=agent,
        session_id=str(session.id),
        messages=agno_messages,
    )

    try:
        run_output = await agent.arun(
            input=prepared_messages,
            session_state=session_state,
        )
    except InputCheckError as error:
        raise HTTPException(status_code=400, detail=error.message) from error

    # Extract text from RunOutput
    response_text = run_output.get_content_as_string() if run_output.content else ""

    # Save assistant response
    await append_session_message(
        db,
        session.id,
        {
            "role": "assistant",
            "content": response_text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    return ChatMessageResponse(response=response_text, session_id=str(session.id))


@router.get("/sessions")
async def list_sessions(
    tenant_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: dict = Depends(get_current_user),
):
    """List chat sessions for a member.

    Args:
        tenant_id: Tenant ID
        db: Database session
        user: Authenticated user from JWT

    Returns:
        List of sessions
    """
    from courtpay_agents.agent.session import get_sessions_for_member

    # Verify user is a member of the tenant and get member info
    membership = await verify_tenant_member(tenant_id, user, db)

    sessions = await get_sessions_for_member(
        db=db,
        tenant_id=tenant_id,
        member_id=str(membership["member_id"]),
    )

    return [
        {
            "id": str(s.id),
            "channel": s.channel,
            "message_count": len(s.messages),
            "updated_at": s.updated_at.isoformat() if s.updated_at else None,
        }
        for s in sessions
    ]
