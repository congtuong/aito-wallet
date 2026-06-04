"""Tests for DreamPhase member discovery."""

import uuid

import pytest
from datetime import datetime, timezone, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_session import AgentSession
from app.agent.memory.members import get_active_member_tenants


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


@pytest.mark.asyncio
async def test_get_active_member_tenants_returns_recent(db_session: AsyncSession):
    """Members with recent sessions are returned."""
    now = datetime.now(timezone.utc)
    t1, t2, m1, m2 = _uuid(), _uuid(), _uuid(), _uuid()

    session1 = AgentSession(
        tenant_id=t1,
        member_id=m1,
        channel="web",
        updated_at=now,
    )
    session2 = AgentSession(
        tenant_id=t1,
        member_id=m2,
        channel="web",
        updated_at=now,
    )
    session3 = AgentSession(
        tenant_id=t2,
        member_id=m1,
        channel="telegram",
        updated_at=now,
    )

    db_session.add_all([session1, session2, session3])
    await db_session.commit()

    result = await get_active_member_tenants(db_session, since_days=30)

    assert len(result) == 3
    assert (str(m1), str(t1)) in result
    assert (str(m2), str(t1)) in result
    assert (str(m1), str(t2)) in result


@pytest.mark.asyncio
async def test_get_active_member_tenants_excludes_old(db_session: AsyncSession):
    """Members with only old sessions are excluded."""
    now = datetime.now(timezone.utc)
    old = now - timedelta(days=31)
    t1, m_old, m_recent = _uuid(), _uuid(), _uuid()

    old_session = AgentSession(
        tenant_id=t1,
        member_id=m_old,
        channel="web",
        updated_at=old,
    )
    recent_session = AgentSession(
        tenant_id=t1,
        member_id=m_recent,
        channel="web",
        updated_at=now,
    )

    db_session.add_all([old_session, recent_session])
    await db_session.commit()

    result = await get_active_member_tenants(db_session, since_days=30)

    assert (str(m_recent), str(t1)) in result
    assert (str(m_old), str(t1)) not in result


@pytest.mark.asyncio
async def test_get_active_member_tenants_distinct(db_session: AsyncSession):
    """Duplicate (member_id, tenant_id) pairs are deduplicated."""
    now = datetime.now(timezone.utc)
    t1, m1 = _uuid(), _uuid()

    for i in range(3):
        db_session.add(
            AgentSession(
                tenant_id=t1,
                member_id=m1,
                channel="web",
                updated_at=now,
            )
        )
    await db_session.commit()

    result = await get_active_member_tenants(db_session, since_days=30)
    assert len(result) == 1
    assert result[0] == (str(m1), str(t1))


@pytest.mark.asyncio
async def test_get_active_member_tenants_empty(db_session: AsyncSession):
    """Empty DB returns empty list."""
    result = await get_active_member_tenants(db_session, since_days=30)
    assert result == []
