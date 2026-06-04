"""Member discovery for DreamPhase scheduling."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import distinct, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_session import AgentSession


async def get_active_member_tenants(
    session: AsyncSession,
    since_days: int = 30,
) -> list[tuple[str, str]]:
    """Return distinct (member_id, tenant_id) pairs with recent agent sessions.

    Args:
        session: SQLAlchemy async session.
        since_days: How many days back to consider a member "active".

    Returns:
        List of (member_id_str, tenant_id_str) tuples.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=since_days)

    stmt = (
        select(distinct(AgentSession.member_id), distinct(AgentSession.tenant_id))
        .where(AgentSession.updated_at >= cutoff)
    )

    # Distinct on two columns returns rows of both values
    # SQLAlchemy distinct() with multiple columns needs a different approach
    stmt = (
        select(AgentSession.member_id, AgentSession.tenant_id)
        .where(AgentSession.updated_at >= cutoff)
        .distinct()
    )

    result = await session.execute(stmt)
    rows = result.all()
    return [(str(row[0]), str(row[1])) for row in rows]
