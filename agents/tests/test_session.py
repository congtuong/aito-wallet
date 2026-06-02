"""Tests for session management (TDD - RED phase)."""
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.session import get_or_create_session, save_message
from app.models.agent_session import AgentSession


@pytest.fixture
def mock_agent_session_model():
    """Mock AgentSession model."""
    session = MagicMock()
    session.id = uuid.uuid4()
    session.tenant_id = uuid.uuid4()
    session.member_id = uuid.uuid4()
    session.channel = "web"
    session.messages = []
    session.created_at = datetime.now(timezone.utc)
    session.updated_at = datetime.now(timezone.utc)
    return session


@pytest.mark.asyncio
async def test_get_or_create_session_new_session(db_session, tenant_id, member_id):
    """Test creating a new session when none exists."""
    # Query to check no sessions exist
    from app.agent.session import get_or_create_session
    from app.models.agent_session import AgentSession

    # Verify no sessions exist initially
    sessions = await get_or_create_session(
        db=db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="web"
    )

    assert sessions is not None
    assert sessions.tenant_id == tenant_id
    assert sessions.member_id == member_id
    assert sessions.channel == "web"
    assert sessions.messages == []


@pytest.mark.asyncio
async def test_get_or_create_session_existing_session(mock_db_session, tenant_id, member_id, mock_agent_session_model):
    """Test loading existing session."""
    # Mock the query to return existing session
    mock_scalars = MagicMock()
    mock_scalars.first.return_value = mock_agent_session_model
    mock_result = MagicMock()
<<<<<<< Updated upstream
    mock_result.scalars.return_value = mock_scalars
=======
    mock_result.scalars.return_value.first.return_value = mock_agent_session_model
>>>>>>> Stashed changes
    mock_db_session.execute.return_value = mock_result

    session = await get_or_create_session(
        db=mock_db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="web"
    )

    assert session == mock_agent_session_model
    # Should NOT add new session
    mock_db_session.add.assert_not_called()


@pytest.mark.asyncio
async def test_get_or_create_session_per_member_isolation(mock_db_session, tenant_id):
    """Test that sessions are isolated per member."""
    member_id_1 = uuid.uuid4()
    member_id_2 = uuid.uuid4()

    # Mock different sessions for different members
    mock_session_1 = MagicMock()
    mock_session_1.id = uuid.uuid4()
    mock_session_1.member_id = member_id_1

    mock_session_2 = MagicMock()
    mock_session_2.id = uuid.uuid4()
    mock_session_2.member_id = member_id_2

    # First call returns session 1, second call returns session 2
    mock_scalars_1 = MagicMock()
    mock_scalars_1.first.return_value = mock_session_1
    mock_result_1 = MagicMock()
<<<<<<< Updated upstream
    mock_result_1.scalars.return_value = mock_scalars_1
=======
    mock_result_1.scalars.return_value.first.return_value = mock_session_1
>>>>>>> Stashed changes

    mock_scalars_2 = MagicMock()
    mock_scalars_2.first.return_value = mock_session_2
    mock_result_2 = MagicMock()
<<<<<<< Updated upstream
    mock_result_2.scalars.return_value = mock_scalars_2
=======
    mock_result_2.scalars.return_value.first.return_value = mock_session_2
>>>>>>> Stashed changes

    mock_db_session.execute.side_effect = [mock_result_1, mock_result_2]

    session_1 = await get_or_create_session(
        db=mock_db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id_1),
        channel="web"
    )

    session_2 = await get_or_create_session(
        db=mock_db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id_2),
        channel="web"
    )

    assert session_1.member_id == member_id_1
    assert session_2.member_id == member_id_2
    assert session_1 != session_2


@pytest.mark.asyncio
async def test_save_message_appends_to_session(mock_db_session, mock_agent_session_model):
    """Test saving a message to session history."""
    message = {
        "role": "user",
        "content": "Tôi có bao nhiêu tiền?",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    await save_message(
        db=mock_db_session,
        session=mock_agent_session_model,
        message=message
    )

    # Verify message was appended
    assert message in mock_agent_session_model.messages
    mock_db_session.flush.assert_called()


@pytest.mark.asyncio
async def test_get_or_create_session_creates_isolated_session_for_non_uuid_telegram_session_id(
    db_session,
    tenant_id,
    member_id,
):
    """Test non-UUID Telegram session ids do not fall back to latest session."""
    existing_session = AgentSession(
        tenant_id=tenant_id,
        member_id=member_id,
        channel="telegram",
        messages=[{"role": "user", "content": "old context"}],
    )
    db_session.add(existing_session)
    await db_session.flush()

    session = await get_or_create_session(
        db=db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="telegram",
        session_id="tg_123456789",
    )

    assert session.id != existing_session.id
    assert session.tenant_id == tenant_id
    assert session.member_id == member_id
    assert session.channel == "telegram"
    assert session.messages == []

    same_session = await get_or_create_session(
        db=db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="telegram",
        session_id="tg_123456789",
    )
    assert same_session.id == session.id


@pytest.mark.asyncio
async def test_get_or_create_session_shares_group_telegram_session_across_members(
    db_session,
    tenant_id,
):
    """Test same Telegram group chat id maps to shared session across members."""
    member_id_1 = uuid.uuid4()
    member_id_2 = uuid.uuid4()

    session_1 = await get_or_create_session(
        db=db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id_1),
        channel="telegram",
        session_id="tg_123456789",
    )
    session_2 = await get_or_create_session(
        db=db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id_2),
        channel="telegram",
        session_id="tg_123456789",
    )

    assert session_1.id == session_2.id
    assert session_1.tenant_id == tenant_id
    assert session_2.tenant_id == tenant_id
    assert session_1.is_shared is True
    assert session_1.external_session_id == "tg_123456789"


@pytest.mark.asyncio
async def test_get_or_create_session_returns_latest_session_when_multiple_exist(
    db_session,
    tenant_id,
    member_id,
):
    """Test fallback lookup returns latest session when member has many sessions."""
    older_session = AgentSession(
        tenant_id=tenant_id,
        member_id=member_id,
        channel="telegram",
        name="older",
        messages=[],
    )
    newer_session = AgentSession(
        tenant_id=tenant_id,
        member_id=member_id,
        channel="telegram",
        name="newer",
        messages=[],
    )
    older_session.updated_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    newer_session.updated_at = datetime.now(timezone.utc)
    db_session.add(older_session)
    db_session.add(newer_session)
    await db_session.flush()

    resolved_session = await get_or_create_session(
        db=db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="telegram",
    )

    assert resolved_session.id == newer_session.id


@pytest.mark.asyncio
async def test_save_message_persists_message_on_real_agent_session(db_session, tenant_id, member_id):
    """Test save_message persists serialized messages on real model."""
    session = AgentSession(
        tenant_id=tenant_id,
        member_id=member_id,
        channel="telegram",
        messages=[],
    )
    db_session.add(session)
    await db_session.flush()

    message = {
        "role": "user",
        "content": "Tôi có bao nhiêu tiền?",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    await save_message(db=db_session, session=session, message=message)
    await db_session.refresh(session)

    assert session.messages == [message]
    assert session._messages

    stmt = select(AgentSession).where(AgentSession.id == session.id)
    result = await db_session.execute(stmt)
    persisted_session = result.scalar_one()
    assert persisted_session.messages == [message]
