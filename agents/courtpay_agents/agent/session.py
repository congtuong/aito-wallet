"""Session management for agent conversations."""

import uuid
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.models.agent_session import AgentSession


async def _find_session_by_id(
    db: AsyncSession,
    session_id: str,
    tenant_uuid: uuid.UUID,
    member_uuid: uuid.UUID,
    channel: str,
) -> AgentSession | None:
    """Look up a session by its explicit UUID (None if absent/unparseable)."""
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
    except (ValueError, TypeError):
        return None
    return session


def _external_key_stmt(
    tenant_uuid: uuid.UUID,
    channel: str,
    external_session_key: str,
) -> Any:
    """The select statement for sessions of one external session key."""
    return (
        select(AgentSession)
        .where(
            AgentSession.tenant_id == tenant_uuid,
            AgentSession.channel == channel,
            AgentSession.external_session_key == external_session_key,
        )
        .order_by(
            AgentSession.updated_at.desc(),
            AgentSession.created_at.desc(),
            AgentSession.id.desc(),
        )
    )


async def _get_or_create_external_session(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    member_uuid: uuid.UUID,
    channel: str,
    external_session_key: str,
) -> AgentSession:
    """Find or create the session bound to an external session key."""
    stmt = _external_key_stmt(tenant_uuid, channel, external_session_key)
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
    try:
        async with db.begin_nested():
            db.add(session)
            await db.flush()
    except IntegrityError:
        result = await db.execute(stmt)
        session = result.scalars().first()
        if session:
            return session
        raise
    return session


async def _get_or_create_default_session(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    member_uuid: uuid.UUID,
    channel: str,
) -> AgentSession:
    """Find or create the member's most recent session without an external key."""
    stmt = (
        select(AgentSession)
        .where(
            AgentSession.tenant_id == tenant_uuid,
            AgentSession.member_id == member_uuid,
            AgentSession.channel == channel,
            AgentSession.external_session_key.is_(None),
        )
        .order_by(
            AgentSession.updated_at.desc(),
            AgentSession.created_at.desc(),
            AgentSession.id.desc(),
        )
    )
    result = await db.execute(stmt)
    session = result.scalars().first()

    if not session:
        session = AgentSession(
            tenant_id=tenant_uuid,
            member_id=member_uuid,
            channel=channel,
            external_session_key=None,
            messages=[],
        )
        db.add(session)
        await db.flush()

    return session


async def get_or_create_session(
    db: AsyncSession,
    tenant_id: str,
    member_id: str,
    channel: str = "web",
    session_id: str | None = None,
    external_session_key: str | None = None,
) -> AgentSession:
    """Get existing session or create new one for member."""
    tenant_uuid = uuid.UUID(tenant_id)
    member_uuid = uuid.UUID(member_id)

    if session_id:
        session = await _find_session_by_id(
            db, session_id, tenant_uuid, member_uuid, channel
        )
        if session:
            return session

    if external_session_key:
        return await _get_or_create_external_session(
            db, tenant_uuid, member_uuid, channel, external_session_key
        )

    return await _get_or_create_default_session(
        db, tenant_uuid, member_uuid, channel
    )


async def append_session_message(
    db: AsyncSession,
    session_id: uuid.UUID,
    message: dict[str, Any],
) -> list[dict[str, Any]]:
    """Append one message, serialized against concurrent appends.

    History is a single JSON column. Senders in a group chat run their turns
    concurrently (locks are per Telegram user), so a writer that loaded the
    list earlier writes it back without the other's message. Lock the row and
    append to the list as it is in the database.

    Returns the full history after the append.
    """
    stmt = (
        select(AgentSession)
        .where(AgentSession.id == session_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    session = (await db.execute(stmt)).scalar_one()
    messages = list(session.messages or [])
    messages.append(message)
    session.messages = messages
    await db.flush()
    return messages


async def get_sessions_for_member(
    db: AsyncSession,
    tenant_id: str,
    member_id: str,
) -> list[AgentSession]:
    """Get all sessions for member, including shared Telegram group sessions."""
    tenant_uuid = uuid.UUID(tenant_id)
    member_uuid = uuid.UUID(member_id)

    stmt = (
        select(AgentSession)
        .where(
            AgentSession.tenant_id == tenant_uuid,
            or_(
                AgentSession.member_id == member_uuid,
                and_(
                    AgentSession.channel == "telegram",
                    AgentSession.external_session_key.is_not(None),
                ),
            ),
        )
        .order_by(
            AgentSession.updated_at.desc(),
            AgentSession.created_at.desc(),
            AgentSession.id.desc(),
        )
    )

    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_new_session(
    db: AsyncSession,
    tenant_id: str,
    member_id: str,
    channel: str = "telegram",
    name: str | None = None,
) -> AgentSession:
    """Create brand new session."""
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
    tenant_id: str,
    member_id: str,
) -> bool:
    """Delete session by ID within tenant/member ownership scope."""
    stmt = select(AgentSession).where(
        AgentSession.id == session_id,
        AgentSession.tenant_id == uuid.UUID(tenant_id),
        AgentSession.member_id == uuid.UUID(member_id),
    )
    result = await db.execute(stmt)
    session = result.scalar_one_or_none()
    if session:
        await db.delete(session)
        await db.flush()
        return True
    return False
