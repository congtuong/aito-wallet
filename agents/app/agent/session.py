"""Session management for agent conversations."""
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_session import AgentSession


TELEGRAM_SESSION_NAMESPACE = uuid.UUID("7e8d8f3f-f2d7-4a5b-8f8f-19412d5b7f51")


def _is_shared_telegram_session(channel: str, session_id: str) -> bool:
    """Return True when external Telegram session id should be shared across members."""
    return channel == "telegram" and session_id.startswith("tg_")


def _resolve_session_uuid(
    session_id: str,
    channel: str,
    tenant_id: str,
    member_id: str,
) -> uuid.UUID:
    """Resolve external session identifiers to stable, scoped UUIDs."""
    try:
        return uuid.UUID(session_id)
    except (ValueError, TypeError):
        scope = f"{channel}:{tenant_id}:{session_id}"
        if not _is_shared_telegram_session(channel, session_id):
            scope = f"{scope}:{member_id}"
        return uuid.uuid5(TELEGRAM_SESSION_NAMESPACE, scope)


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
<<<<<<< Updated upstream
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
=======
    resolved_session_uuid: uuid.UUID | None = None

    # If session_id is provided, resolve to stable UUID first (for shared group context)
    if session_id:
        resolved_session_uuid = _resolve_session_uuid(
            session_id=session_id,
            channel=channel,
            tenant_id=tenant_id,
            member_id=member_id,
        )
        shared_session = _is_shared_telegram_session(channel, session_id)
        filters = [
            AgentSession.id == resolved_session_uuid,
            AgentSession.tenant_id == uuid.UUID(tenant_id),
            AgentSession.channel == channel,
        ]
        if shared_session:
            filters.extend([
                AgentSession.is_shared.is_(True),
                AgentSession.external_session_id == session_id,
            ])
        else:
            filters.append(AgentSession.member_id == uuid.UUID(member_id))

        stmt = select(AgentSession).where(*filters)
        result = await db.execute(stmt)
        session = result.scalar_one_or_none()
        if session:
            return session

        if channel == "telegram":
            session = AgentSession(
                id=resolved_session_uuid,
                tenant_id=uuid.UUID(tenant_id),
                member_id=uuid.UUID(member_id),
                channel=channel,
                external_session_id=session_id if shared_session else None,
                is_shared=shared_session,
                messages=[],
            )
            try:
                async with db.begin_nested():
                    db.add(session)
                    await db.flush()
            except IntegrityError:
                result = await db.execute(stmt)
                session = result.scalar_one_or_none()
                if session:
                    return session
                raise
            return session
>>>>>>> Stashed changes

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
        .order_by(
            AgentSession.updated_at.desc(),
            AgentSession.created_at.desc(),
            AgentSession.id.desc(),
        )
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
<<<<<<< Updated upstream
        # Never reuse a caller-provided session UUID unless it matched the same scope above.
=======
        if resolved_session_uuid:
            session_kwargs["id"] = resolved_session_uuid
>>>>>>> Stashed changes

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
    messages = session.messages
    messages.append(message)
    session.messages = messages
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
        or_(
            AgentSession.member_id == uuid.UUID(member_id),
            (
                (AgentSession.channel == "telegram")
                & AgentSession.is_shared.is_(True)
            ),
        ),
    ).order_by(
        AgentSession.updated_at.desc(),
        AgentSession.created_at.desc(),
        AgentSession.id.desc(),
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
    tenant_id: str,
    member_id: str,
) -> bool:
    """Delete a session by ID within tenant/member ownership scope.

    Args:
        db: Database session
        session_id: AgentSession ID to delete
        tenant_id: Tenant ID that owns session
        member_id: Member ID requesting deletion

    Returns:
        True if deleted, False if not found
    """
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
