"""Tests for session helpers - create_new_session, delete_session (TDD - RED phase)."""
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.session import (
    create_new_session,
    delete_session,
    get_or_create_session,
    get_sessions_for_member,
)


@pytest.mark.asyncio
async def test_create_new_session_creates_fresh_session(
    db_session: AsyncSession,
) -> None:
    """Creates a new session even if one already exists for the member."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    # Create first session via existing path
    session1 = await create_new_session(
        db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="telegram",
    )

    # Create second session
    session2 = await create_new_session(
        db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="telegram",
    )

    assert session1.id != session2.id
    assert session2.tenant_id == tenant_id
    assert session2.member_id == member_id
    assert session2.channel == "telegram"


@pytest.mark.asyncio
async def test_create_new_session_with_name(
    db_session: AsyncSession,
) -> None:
    """Creates a session with a user-provided name."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    session = await create_new_session(
        db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="telegram",
        name="Thang 5 booking",
    )

    assert session.name == "Thang 5 booking"


@pytest.mark.asyncio
async def test_create_new_session_without_name(
    db_session: AsyncSession,
) -> None:
    """Creates a session without a name (name is None)."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    session = await create_new_session(
        db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="telegram",
    )

    assert session.name is None


@pytest.mark.asyncio
async def test_delete_session_removes_session(
    db_session: AsyncSession,
) -> None:
    """Deletes a session by ID."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    session = await create_new_session(
        db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="telegram",
    )
    session_id = session.id
    await db_session.flush()

    result = await delete_session(
        db_session,
        session_id,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
    )

    assert result is True

    # Verify it's gone
    sessions = await get_sessions_for_member(
        db_session, str(tenant_id), str(member_id)
    )
    assert len(sessions) == 0


@pytest.mark.asyncio
async def test_delete_session_nonexistent_returns_false(
    db_session: AsyncSession,
) -> None:
    """Returns False when trying to delete a nonexistent session."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    result = await delete_session(
        db_session,
        uuid.uuid4(),
        tenant_id=str(tenant_id),
        member_id=str(member_id),
    )
    assert result is False


@pytest.mark.asyncio
<<<<<<< Updated upstream
async def test_get_or_create_session_does_not_reuse_foreign_session_id(
    db_session: AsyncSession,
) -> None:
    """Does not reuse a session UUID that belongs to a different member."""
    tenant_a = uuid.uuid4()
    member_a = uuid.uuid4()
    tenant_b = uuid.uuid4()
    member_b = uuid.uuid4()

    foreign_session = await create_new_session(
        db_session,
        tenant_id=str(tenant_a),
        member_id=str(member_a),
        channel="telegram",
    )

    resolved_session = await get_or_create_session(
        db=db_session,
        tenant_id=str(tenant_b),
        member_id=str(member_b),
        channel="telegram",
        session_id=str(foreign_session.id),
    )

    assert resolved_session.id != foreign_session.id
    assert resolved_session.tenant_id == tenant_b
    assert resolved_session.member_id == member_b


@pytest.mark.asyncio
async def test_get_or_create_session_keeps_group_sessions_isolated_from_dm_sessions(
    db_session: AsyncSession,
) -> None:
    """Group chat sessions should not reuse an existing DM telegram session."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    dm_session = await create_new_session(
        db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="telegram",
    )

    group_session = await get_or_create_session(
        db=db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="telegram",
        external_session_key="telegram_group:-100123",
    )

    assert group_session.id != dm_session.id
    assert group_session.external_session_key == "telegram_group:-100123"
=======
async def test_delete_session_rejects_wrong_member(
    db_session: AsyncSession,
) -> None:
    """Does not delete session when member does not own it."""
    tenant_id = uuid.uuid4()
    owner_member_id = uuid.uuid4()
    other_member_id = uuid.uuid4()

    session = await create_new_session(
        db_session,
        tenant_id=str(tenant_id),
        member_id=str(owner_member_id),
        channel="telegram",
    )

    result = await delete_session(
        db_session,
        session.id,
        tenant_id=str(tenant_id),
        member_id=str(other_member_id),
    )

    assert result is False


@pytest.mark.asyncio
async def test_delete_shared_session_rejects_non_owner(
    db_session: AsyncSession,
) -> None:
    """Shared Telegram session should not be deletable by another member."""
    tenant_id = uuid.uuid4()
    owner_member_id = uuid.uuid4()
    other_member_id = uuid.uuid4()

    shared_session = await create_new_session(
        db_session,
        tenant_id=str(tenant_id),
        member_id=str(owner_member_id),
        channel="telegram",
    )
    shared_session.is_shared = True
    shared_session.external_session_id = "tg_123456789"
    await db_session.flush()

    result = await delete_session(
        db_session,
        shared_session.id,
        tenant_id=str(tenant_id),
        member_id=str(other_member_id),
    )

    assert result is False


@pytest.mark.asyncio
async def test_get_sessions_for_member_includes_shared_telegram_sessions(
    db_session: AsyncSession,
) -> None:
    """Shared Telegram sessions should be visible to other members in tenant."""
    tenant_id = uuid.uuid4()
    owner_member_id = uuid.uuid4()
    other_member_id = uuid.uuid4()

    shared_session = await create_new_session(
        db_session,
        tenant_id=str(tenant_id),
        member_id=str(owner_member_id),
        channel="telegram",
    )
    shared_session.is_shared = True
    shared_session.external_session_id = "tg_123456789"
    await db_session.flush()

    sessions = await get_sessions_for_member(
        db_session,
        str(tenant_id),
        str(other_member_id),
    )

    assert [session.id for session in sessions] == [shared_session.id]


@pytest.mark.asyncio
async def test_get_sessions_for_member_excludes_non_telegram_shared_sessions(
    db_session: AsyncSession,
) -> None:
    """Shared visibility expansion should stay limited to Telegram sessions."""
    tenant_id = uuid.uuid4()
    owner_member_id = uuid.uuid4()
    other_member_id = uuid.uuid4()

    shared_web_session = await create_new_session(
        db_session,
        tenant_id=str(tenant_id),
        member_id=str(owner_member_id),
        channel="web",
    )
    shared_web_session.is_shared = True
    shared_web_session.external_session_id = "web-shared"
    await db_session.flush()

    sessions = await get_sessions_for_member(
        db_session,
        str(tenant_id),
        str(other_member_id),
    )

    assert sessions == []
>>>>>>> Stashed changes
