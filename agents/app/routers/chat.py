"""Chat router for agent message handling."""
import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.factory import create_agent
from app.agent.session import get_or_create_session, save_message
from app.database import get_db
from app.models.agent_session import AgentSession

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatMessageRequest(BaseModel):
    """Request model for chat message."""

    tenant_id: str
    member_id: str
    message: str


class ChatMessageResponse(BaseModel):
    """Response model for chat message."""

    response: str
    session_id: str


@router.post("/message", response_model=ChatMessageResponse)
async def chat_message(
    request: ChatMessageRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Send message to agent and get response.

    Args:
        request: Chat message request
        db: Database session

    Returns:
        Agent response with session ID
    """
    # Get or create session
    session = await get_or_create_session(
        db=db,
        tenant_id=request.tenant_id,
        member_id=request.member_id,
        channel="web",
    )

    # Save user message
    await save_message(
        db,
        session,
        {
            "role": "user",
            "content": request.message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    # Create agent
    agent = await create_agent(
        session_id=str(session.id),
        tenant_id=request.tenant_id,
        member_id=request.member_id,
        db=db,
    )

    # Run agent (arun is the async variant of run)
    run_output = await agent.arun(request.message)

    # Extract text from RunOutput
    response_text = run_output.get_content_as_string() if run_output.content else ""

    # Save assistant response
    await save_message(
        db,
        session,
        {
            "role": "assistant",
            "content": response_text,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )

    return ChatMessageResponse(response=response_text, session_id=str(session.id))


@router.get("/sessions")
async def list_sessions(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """List chat sessions for a member.

    Args:
        tenant_id: Tenant ID
        member_id: Member ID
        db: Database session

    Returns:
        List of sessions
    """
    from app.agent.session import get_sessions_for_member

    sessions = await get_sessions_for_member(
        db=db,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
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
