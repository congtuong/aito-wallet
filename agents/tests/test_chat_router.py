"""Tests for chat router (TDD - RED phase)."""
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from courtpay_agents.main import app
from courtpay_agents.database import get_db
from courtpay_agents.auth import get_current_user


def _override_current_user(user: dict):
    """A ``get_current_user`` stand-in returning the given verified user."""
    async def override_get_current_user():
        return user

    return override_get_current_user

@pytest.fixture
def client(db_session):
    """Test client for FastAPI app with database override."""

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


@pytest.fixture
def mock_agent():
    """Mock agent for testing."""
    agent = MagicMock()
    agent.arun = AsyncMock(
        return_value=MagicMock(
            content="Bạn có 500,000 VND",
            get_content_as_string=lambda: "Bạn có 500,000 VND",
        )
    )
    agent.aget_session = AsyncMock(return_value=None)
    agent.model = MagicMock()
    return agent


@pytest.fixture
def mock_auth_user(user_id):
    """Mock authenticated user."""
    return {"user_id": user_id}


@pytest.fixture
def mock_membership(user_id, tenant_id, member_id):
    """Mock tenant membership."""
    return {
        "user_id": user_id,
        "tenant_id": tenant_id,
        "member_id": member_id,
        "member_name": "Test Member"
    }


def _make_mock_prepare_chat_run():
    """Return a mock prepare_chat_run that passes through messages unchanged."""
    async def mock_prepare_chat_run(agent, session_id, messages):
        return messages, {}, MagicMock(), None
    return mock_prepare_chat_run


@pytest.mark.asyncio
async def test_post_chat_message_success(client, mock_agent, tenant_id, member_id, mock_auth_user, mock_membership):
    """Test POST /api/chat/message returns agent response."""
    # Override dependencies

    app.dependency_overrides[get_current_user] = _override_current_user(mock_auth_user)

    with patch("courtpay_agents.routers.chat.get_or_create_session") as mock_get_session, \
         patch("courtpay_agents.routers.chat.verify_tenant_member", AsyncMock(return_value=mock_membership)), \
         patch("courtpay_agents.routers.chat.create_agent", return_value=mock_agent) as mock_create_agent, \
         patch("courtpay_agents.routers.chat.append_session_message"), \
         patch("courtpay_agents.routers.chat.prepare_chat_run", side_effect=_make_mock_prepare_chat_run()):
        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_session.messages = [
            {"role": "user", "content": "Hello", "timestamp": "2024-01-01T00:00:00Z"},
        ]
        mock_get_session.return_value = mock_session

        response = client.post(
            "/api/chat/message",
            json={
                "tenant_id": str(tenant_id),
                "message": "Tôi có bao nhiêu tiền?"
            }
        )

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["ok"] is True
        data = body["data"]
        assert "response" in data
        assert "session_id" in data
        assert data["response"] == "Bạn có 500,000 VND"
        mock_agent.arun.assert_called_once()
        call_kwargs = mock_agent.arun.call_args.kwargs
        assert "input" in call_kwargs
        assert len(call_kwargs["input"]) == 1
        assert call_kwargs["input"][0].role == "user"

    # Clean up
    del app.dependency_overrides[get_current_user]


@pytest.mark.asyncio
async def test_post_chat_message_creates_agent_with_correct_params(client, mock_agent, tenant_id, member_id, mock_auth_user, mock_membership):
    """Test that agent is created with correct tenant and member context."""
    # Override dependencies

    app.dependency_overrides[get_current_user] = _override_current_user(mock_auth_user)

    with patch("courtpay_agents.routers.chat.get_or_create_session") as mock_get_session, \
         patch("courtpay_agents.routers.chat.verify_tenant_member", AsyncMock(return_value=mock_membership)), \
         patch("courtpay_agents.routers.chat.create_agent", return_value=mock_agent) as mock_create_agent, \
         patch("courtpay_agents.routers.chat.append_session_message"), \
         patch("courtpay_agents.routers.chat.prepare_chat_run", side_effect=_make_mock_prepare_chat_run()):
        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_get_session.return_value = mock_session

        client.post(
            "/api/chat/message",
            json={
                "tenant_id": str(tenant_id),
                "message": "Hello"
            }
        )

        # Verify create_agent was called with correct parameters
        mock_create_agent.assert_called_once()
        call_args = mock_create_agent.call_args
        assert call_args[1]["tenant_id"] == str(tenant_id)
        assert call_args[1]["member_id"] == str(member_id)
        # BYOK resolution keys off the authenticated user, so the factory must
        # receive the JWT user id (without it, every request raised
        # MissingLLMKeyError).
        assert call_args[1]["user_id"] == str(mock_auth_user["user_id"])

    # Clean up
    del app.dependency_overrides[get_current_user]


@pytest.mark.asyncio
async def test_post_chat_message_saves_user_message(client, mock_agent, tenant_id, member_id, mock_auth_user, mock_membership):
    """Test that user message is saved to session."""
    # Override dependencies

    app.dependency_overrides[get_current_user] = _override_current_user(mock_auth_user)

    with patch("courtpay_agents.routers.chat.get_or_create_session") as mock_get_session, \
         patch("courtpay_agents.routers.chat.verify_tenant_member", AsyncMock(return_value=mock_membership)), \
         patch("courtpay_agents.routers.chat.create_agent", return_value=mock_agent), \
         patch("courtpay_agents.routers.chat.append_session_message") as mock_save, \
         patch("courtpay_agents.routers.chat.prepare_chat_run", side_effect=_make_mock_prepare_chat_run()):
        mock_session = MagicMock()
        mock_session.id = uuid.uuid4()
        mock_get_session.return_value = mock_session

        user_message = "Tôi có bao nhiêu tiền?"
        client.post(
            "/api/chat/message",
            json={
                "tenant_id": str(tenant_id),
                "message": user_message
            }
        )

        # Verify save_message was called for user message
        assert mock_save.call_count >= 1  # At least user message

    # Clean up
    del app.dependency_overrides[get_current_user]


@pytest.mark.asyncio
async def test_get_sessions_list(client, db_session, tenant_id, member_id, mock_auth_user, mock_membership):
    """Test GET /api/chat/sessions returns session list."""
    # Create tenant_members table and insert test data
    from sqlalchemy import text

    await db_session.execute(
        text("""
            CREATE TABLE IF NOT EXISTS tenant_members (
                id CHAR(32) PRIMARY KEY,
                tenant_id CHAR(32) NOT NULL,
                user_id CHAR(32),
                name VARCHAR NOT NULL,
                phone VARCHAR,
                balance INTEGER DEFAULT 0,
                role VARCHAR DEFAULT 'member',
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
    )
    await db_session.execute(
        text("DELETE FROM tenant_members")
    )
    await db_session.execute(
        text("""
            INSERT INTO tenant_members (id, tenant_id, user_id, name, role, balance, joined_at)
            VALUES (:id, :tenant_id, :user_id, :name, :role, :balance, :joined_at)
        """),
        {
            "id": member_id.hex,
            "tenant_id": tenant_id.hex,
            "user_id": mock_auth_user["user_id"].hex,
            "name": "Test Member",
            "role": "member",
            "balance": 0,
            "joined_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    await db_session.commit()

    # Create a test session
    from courtpay_agents.agent.session import get_or_create_session

    session = await get_or_create_session(
        db=db_session,
        tenant_id=str(tenant_id),
        member_id=str(member_id),
        channel="web"
    )


    app.dependency_overrides[get_current_user] = _override_current_user(mock_auth_user)

    with patch("courtpay_agents.routers.chat.verify_tenant_member", AsyncMock(return_value=mock_membership)):
        response = client.get(
            f"/api/chat/sessions?tenant_id={tenant_id}"
        )

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["ok"] is True
        data = body["data"]
        assert len(data) >= 1
        assert data[0]["channel"] == "web"

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_post_chat_message_without_auth_returns_401(client, tenant_id):
    """Test POST /api/chat/message without authentication returns 401."""
    response = client.post(
        "/api/chat/message",
        json={
            "tenant_id": str(tenant_id),
            "message": "Hello"
        }
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio
async def test_get_sessions_without_auth_returns_401(client, tenant_id):
    """Test GET /api/chat/sessions without authentication returns 401."""
    response = client.get(
        f"/api/chat/sessions?tenant_id={tenant_id}"
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
