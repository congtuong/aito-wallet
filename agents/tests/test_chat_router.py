"""Tests for chat router (TDD - RED phase)."""
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.agent.factory import create_agent
from app.database import get_db


@pytest.fixture
def client(db_session):
    """Test client for FastAPI app with database override."""
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def mock_agent():
    """Mock agent for testing."""
    agent = MagicMock()
    agent.run = AsyncMock(return_value="Bạn có 500,000 VND")
    return agent


@pytest.mark.asyncio
async def test_post_chat_message_success(client, mock_agent, tenant_id, member_id):
    """Test POST /api/chat/message returns agent response."""
    with patch("app.routers.chat.get_or_create_session") as mock_get_session, \
         patch("app.routers.chat.create_agent", return_value=mock_agent) as mock_create_agent, \
         patch("app.routers.chat.save_message"):
        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_get_session.return_value = mock_session

        response = client.post(
            "/api/chat/message",
            json={
                "tenant_id": str(tenant_id),
                "member_id": str(member_id),
                "message": "Tôi có bao nhiêu tiền?"
            }
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "response" in data
        assert "session_id" in data
        assert data["response"] == "Bạn có 500,000 VND"
        mock_agent.run.assert_called_once()


@pytest.mark.asyncio
async def test_post_chat_message_creates_agent_with_correct_params(client, mock_agent, tenant_id, member_id):
    """Test that agent is created with correct tenant and member context."""
    with patch("app.routers.chat.get_or_create_session") as mock_get_session, \
         patch("app.routers.chat.create_agent", return_value=mock_agent) as mock_create_agent, \
         patch("app.routers.chat.save_message"):
        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_get_session.return_value = mock_session

        client.post(
            "/api/chat/message",
            json={
                "tenant_id": str(tenant_id),
                "member_id": str(member_id),
                "message": "Hello"
            }
        )

        # Verify create_agent was called with correct parameters
        mock_create_agent.assert_called_once()
        call_args = mock_create_agent.call_args
        assert call_args[1]["tenant_id"] == str(tenant_id)
        assert call_args[1]["member_id"] == str(member_id)


@pytest.mark.asyncio
async def test_post_chat_message_saves_user_message(client, mock_agent, tenant_id, member_id):
    """Test that user message is saved to session."""
    with patch("app.routers.chat.get_or_create_session") as mock_get_session, \
         patch("app.routers.chat.create_agent", return_value=mock_agent), \
         patch("app.routers.chat.save_message") as mock_save:
        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_get_session.return_value = mock_session

        user_message = "Tôi có bao nhiêu tiền?"
        client.post(
            "/api/chat/message",
            json={
                "tenant_id": str(tenant_id),
                "member_id": str(member_id),
                "message": user_message
            }
        )

        # Verify save_message was called for user message
        assert mock_save.call_count >= 1  # At least user message


@pytest.mark.asyncio
async def test_get_sessions_list(client, db_session, tenant_id, member_id):
    """Test GET /api/chat/sessions returns session list."""
    # Create a test session
    from app.agent.session import get_or_create_session

    session = await get_or_create_session(
        db=db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="web"
    )

    response = client.get(
        f"/api/chat/sessions?tenant_id={tenant_id}&member_id={member_id}"
    )

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert len(data) >= 1
    assert data[0]["channel"] == "web"


@pytest.mark.asyncio
async def test_post_chat_message_missing_field_returns_400(client, tenant_id):
    """Test POST /api/chat/message with missing required field."""
    response = client.post(
        "/api/chat/message",
        json={
            "tenant_id": str(tenant_id),
            "message": "Hello"
            # Missing member_id
        }
    )

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
