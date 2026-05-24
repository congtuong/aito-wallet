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
    session_id: str | None = None,
    external_session_key: str | None = None,
) -> AgentSession:
    """Get existing session or create new one for member.

    Args:
        db: Database session
        tenant_id: Tenant ID
        member_id: Member ID
        channel: Channel type ("web" or "telegram")
        session_id: Optional specific session ID string
        external_session_key: Optional stable non-UUID session key for shared channels

    Returns:
        AgentSession instance
    """
    tenant_uuid = uuid.UUID(tenant_id)
    member_uuid = uuid.UUID(member_id)

    # If session_id is provided, only reuse it when it belongs to the same scope.
    if session_id:
        try:
            session_uuid = uuid.UUID(session_id)
            stmt = select(AgentSession).where(
                AgentSession.id == session_uuid,
                AgentSession.tenant_id == tenant_uuid,
                AgentSession.member_id == member_uuid,
                AgentSession.channel == channel,
            )
            result = await db.execute(stmt)
            session = result.scalar_one_or_none()
            if session:
                return session
        except (ValueError, TypeError):
            pass

    if external_session_key:
        stmt = (
            select(AgentSession)
            .where(
                AgentSession.tenant_id == tenant_uuid,
                AgentSession.channel == channel,
                AgentSession.external_session_key == external_session_key,
            )
            .order_by(AgentSession.updated_at.desc())
        )
        result = await db.execute(stmt)
        session = result.scalars().first()
        if session:
            return session

        session = AgentSession(
            tenant_id=tenant_uuid,
            member_id=member_uuid,
            channel=channel,
            external_session_key=external_session_key,
            messages=[],
        )
        db.add(session)
        await db.flush()
        return session

    # Try to find existing session by tenant/member/channel
    stmt = (
        select(AgentSession)
        .where(
            AgentSession.tenant_id == tenant_uuid,
            AgentSession.member_id == member_uuid,
            AgentSession.channel == channel,
            AgentSession.external_session_key.is_(None),
        )
        .order_by(AgentSession.updated_at.desc())
    )

    result = await db.execute(stmt)
    session = result.scalars().first()

    # Create new session if none exists
    if not session:
        session_kwargs = {
            "tenant_id": tenant_uuid,
            "member_id": member_uuid,
            "channel": channel,
            "external_session_key": external_session_key,
            "messages": [],
        }
        # Never reuse a caller-provided session UUID unless it matched the same scope above.

        session = AgentSession(**session_kwargs)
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


async def create_new_session(
    db: AsyncSession,
    tenant_id: str,
    member_id: str,
    channel: str = "telegram",
    name: str | None = None,
) -> AgentSession:
    """Create a brand new session (never reuses existing).

    Args:
        db: Database session
        tenant_id: Tenant ID
        member_id: Member ID
        channel: Channel type ("web" or "telegram")
        name: Optional user-facing session name

    Returns:
        New AgentSession instance
    """
    session = AgentSession(
        tenant_id=uuid.UUID(tenant_id),
        member_id=uuid.UUID(member_id),
        channel=channel,
        messages=[],
    )
    if name:
        session.name = name
    db.add(session)
    await db.flush()
    return session


async def delete_session(
    db: AsyncSession,
    session_id: uuid.UUID,
) -> bool:
    """Delete a session by ID.

    Args:
        db: Database session
        session_id: AgentSession ID to delete

    Returns:
        True if deleted, False if not found
    """
    stmt = select(AgentSession).where(AgentSession.id == session_id)
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if session:
        await db.delete(session)
        await db.flush()
        return True
    return False
