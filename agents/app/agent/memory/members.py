"""Member + user discovery for scheduled tasks (DreamPhase, consolidation, decay)."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import distinct, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_session import AgentSession
from app.models.user_skill_profile import UserSkillProfile as UserSkillProfileRow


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
        select(AgentSession.member_id, AgentSession.tenant_id)
        .where(AgentSession.updated_at >= cutoff)
        .distinct()
    )

    result = await session.execute(stmt)
    rows = result.all()
    return [(str(row[0]), str(row[1])) for row in rows]


async def get_active_user_ids(
    session: AsyncSession,
    since_days: int = 30,
) -> list[str]:
    """Return distinct user_ids (UUIDs) with profile activity in the last N days.

    Used by consolidation + decay cron jobs. User-scope, not tenant-scope
    (profiles are per-user, not per-tenant).
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=since_days)
    stmt = select(distinct(UserSkillProfileRow.user_id)).where(
        UserSkillProfileRow.updated_at >= cutoff
    )
    result = await session.execute(stmt)
    rows = result.all()
    return [str(row[0]) for row in rows]
