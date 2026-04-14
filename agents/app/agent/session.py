"""Session management for agent conversations."""
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_session import AgentSession


async def get_or_create_session(
    db: AsyncSession,
    tenant_id: str,
    member_id: str,
    channel: str = "web",
) -> AgentSession:
    """Get existing session or create new one for member.

    Args:
        db: Database session
        tenant_id: Tenant ID
        member_id: Member ID
        channel: Channel type ("web" or "telegram")

    Returns:
        AgentSession instance
    """
    # Try to find existing session
    stmt = select(AgentSession).where(
        AgentSession.tenant_id == uuid.UUID(tenant_id),
        AgentSession.member_id == uuid.UUID(member_id),
        AgentSession.channel == channel,
    ).order_by(AgentSession.updated_at.desc())

    result = await db.execute(stmt)
    session = result.scalar_one_or_none()

    # Create new session if none exists
    if not session:
        session = AgentSession(
            tenant_id=uuid.UUID(tenant_id),
            member_id=uuid.UUID(member_id),
            channel=channel,
            messages=[],
        )
        db.add(session)
        await db.flush()

    return session


async def save_message(
    db: AsyncSession,
    session: AgentSession,
    message: dict[str, Any],
) -> None:
    """Save a message to session history.

    Args:
        db: Database session
        session: AgentSession instance
        message: Message dict with role, content, timestamp
    """
    session.messages.append(message)
    await db.flush()


async def get_sessions_for_member(
    db: AsyncSession,
    tenant_id: str,
    member_id: str,
) -> list[AgentSession]:
    """Get all sessions for a member.

    Args:
        db: Database session
        tenant_id: Tenant ID
        member_id: Member ID

    Returns:
        List of AgentSession instances
    """
    stmt = select(AgentSession).where(
        AgentSession.tenant_id == uuid.UUID(tenant_id),
        AgentSession.member_id == uuid.UUID(member_id),
    ).order_by(AgentSession.updated_at.desc())

    result = await db.execute(stmt)
    return list(result.scalars().all())
