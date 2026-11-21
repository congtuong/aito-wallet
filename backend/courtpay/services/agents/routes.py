import uuid
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.agents import (
    AgentSessionCreate,
    AgentSessionUpdate,
    AgentSessionResponse,
    AgentSessionListResponse,
)
from courtpay.services.agents.service import AgentService
from courtpay.shared.dependencies import get_tenant_member

router = APIRouter(prefix="/api/t/{tenant_id}/agents", tags=["Agents"])


@router.get("/sessions", response_model=AgentSessionListResponse)
async def list_agent_sessions(
    tenant_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    member: Annotated[TenantMember, Depends(get_tenant_member)],
):
    """List chat sessions for the current member in this tenant."""
    svc = AgentService(db)
    sessions = await svc.list_sessions(tenant_id, member.id)
    return {"items": sessions, "total": len(sessions)}


@router.post("/sessions", response_model=AgentSessionResponse)
async def create_agent_session(
    tenant_id: uuid.UUID,
    body: AgentSessionCreate,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    member: Annotated[TenantMember, Depends(get_tenant_member)],
):
    """Create a new chat session."""
    svc = AgentService(db)
    return await svc.create_session(tenant_id, member.id, body)


@router.get("/sessions/{session_id}", response_model=AgentSessionResponse)
async def get_agent_session(
    tenant_id: uuid.UUID,
    session_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    member: Annotated[TenantMember, Depends(get_tenant_member)],
):
    """Get a specific chat session."""
    svc = AgentService(db)
    session = await svc.get_session(session_id)
    if not session or session.tenant_id != tenant_id or session.member_id != member.id:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.patch("/sessions/{session_id}", response_model=AgentSessionResponse)
async def update_agent_session(
    tenant_id: uuid.UUID,
    session_id: uuid.UUID,
    body: AgentSessionUpdate,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    member: Annotated[TenantMember, Depends(get_tenant_member)],
):
    """Update a chat session (messages or name)."""
    svc = AgentService(db)
    # Security check
    session = await svc.get_session(session_id)
    if not session or session.tenant_id != tenant_id or session.member_id != member.id:
        raise HTTPException(status_code=404, detail="Session not found")

    return await svc.update_session(session_id, body)


@router.delete("/sessions/{session_id}")
async def delete_agent_session(
    tenant_id: uuid.UUID,
    session_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    member: Annotated[TenantMember, Depends(get_tenant_member)],
):
    """Delete a chat session."""
    svc = AgentService(db)
    # Security check
    session = await svc.get_session(session_id)
    if not session or session.tenant_id != tenant_id or session.member_id != member.id:
        raise HTTPException(status_code=404, detail="Session not found")

    await svc.delete_session(session_id)
    return {"status": "success"}
