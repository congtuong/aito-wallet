"""Tests for session management (TDD - RED phase)."""
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.session import get_or_create_session, save_message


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
    mock_result.scalars.return_value = mock_scalars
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
    mock_result_1.scalars.return_value = mock_scalars_1

    mock_scalars_2 = MagicMock()
    mock_scalars_2.first.return_value = mock_session_2
    mock_result_2 = MagicMock()
    mock_result_2.scalars.return_value = mock_scalars_2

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
