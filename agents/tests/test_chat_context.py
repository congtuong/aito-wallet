"""Tests for chat endpoint context enforcement (TDD - RED phase)."""
from unittest.mock import AsyncMock, Mock, patch

import pytest
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport

from app.auth import get_current_user
from app.main import app
from app.database import get_db


@pytest.mark.asyncio
async def test_chat_uses_member_id_from_auth_not_request_body(db_session):
    """Test that chat endpoint uses member_id from JWT auth, not from request body."""
    # Create mock verified membership (from JWT)
    mock_membership = {
        "member_id": "verified-member-123",
        "tenant_id": "tenant-abc",
        "role": "member",
    }

    # Mock auth dependencies to return verified membership
    async def mock_get_current_user():
        return {"user_id": "user-123", "email": "test@example.com"}

    async def mock_verify_tenant_member(tenant_id, user, db):
        return mock_membership

    # Mock agent creation to capture what's passed
    captured_agent_params = {}

    async def mock_create_agent(*args, **kwargs):
        captured_agent_params.update(kwargs)
        mock_agent = Mock()
        mock_agent.arun = AsyncMock(return_value=Mock(get_content_as_string=lambda: "Response"))
        return mock_agent

    async def mock_prepare_chat_run(*args, **kwargs):
        messages = kwargs.get("messages", [])
        return messages, {}, Mock(), None

    # Mock session operations
    mock_session = Mock()
    mock_session.id = "session-123"
    mock_session.messages = []

    async def mock_get_or_create_session(*args, **kwargs):
        return mock_session

    async def mock_save_message(*args, **kwargs):
        pass

    app.dependency_overrides[get_current_user] = mock_get_current_user
    try:
        with patch(
            "app.routers.chat.verify_tenant_member", side_effect=mock_verify_tenant_member
        ), patch(
            "app.routers.chat.create_agent", side_effect=mock_create_agent
        ), patch(
            "app.routers.chat.get_or_create_session", side_effect=mock_get_or_create_session
        ), patch(
            "app.routers.chat.save_message", side_effect=mock_save_message
        ), patch(
            "app.routers.chat.prepare_chat_run", side_effect=mock_prepare_chat_run
        ):
            # Create async client
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                # Send request - note: member_id is NOT in request body (only tenant_id)
                response = await client.post(
                    "/api/chat/message",
                    json={
                        "tenant_id": "tenant-abc",
                        "message": "Hello",
                    },
                    headers={"Authorization": "Bearer fake-token"},
                )

                # Verify response is successful
                assert response.status_code == 200

                # Verify agent was created with member_id from JWT (verify_tenant_member)
                # NOT from request body
                assert "member_id" in captured_agent_params
                assert captured_agent_params["member_id"] == "verified-member-123"
                assert captured_agent_params["tenant_id"] == "tenant-abc"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_chat_session_state_has_verified_context(db_session):
    """Test that agent session_state has verified tenant_id and member_id."""
    mock_membership = {
        "member_id": "member-from-jwt",
        "tenant_id": "tenant-from-request",
        "role": "member",
    }

    async def mock_get_current_user():
        return {"user_id": "user-123", "email": "test@example.com"}

    async def mock_verify_tenant_member(tenant_id, user, db):
        return mock_membership

    captured_agent_params = {}

    async def mock_create_agent(*args, **kwargs):
        captured_agent_params.update(kwargs)
        mock_agent = Mock()
        mock_agent.arun = AsyncMock(return_value=Mock(get_content_as_string=lambda: "Response"))
        return mock_agent

    async def mock_prepare_chat_run(*args, **kwargs):
        messages = kwargs.get("messages", [])
        return messages, {}, Mock(), None

    mock_session = Mock()
    mock_session.id = "session-123"
    mock_session.messages = []

    async def mock_get_or_create_session(*args, **kwargs):
        return mock_session

    async def mock_save_message(*args, **kwargs):
        pass

    app.dependency_overrides[get_current_user] = mock_get_current_user
    try:
        with patch(
            "app.routers.chat.verify_tenant_member", side_effect=mock_verify_tenant_member
        ), patch(
            "app.routers.chat.create_agent", side_effect=mock_create_agent
        ), patch(
            "app.routers.chat.get_or_create_session", side_effect=mock_get_or_create_session
        ), patch(
            "app.routers.chat.save_message", side_effect=mock_save_message
        ), patch(
            "app.routers.chat.prepare_chat_run", side_effect=mock_prepare_chat_run
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/chat/message",
                    json={
                        "tenant_id": "tenant-from-request",
                        "message": "Hello",
                    },
                    headers={"Authorization": "Bearer fake-token"},
                )

                assert response.status_code == 200

                # Verify create_agent receives verified values
                assert captured_agent_params["tenant_id"] == "tenant-from-request"
                assert captured_agent_params["member_id"] == "member-from-jwt"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_chat_rejects_request_without_auth(db_session):
    """Test that chat endpoint rejects requests without JWT authentication."""
    app.dependency_overrides.clear()
    with patch("app.database.get_db", return_value=db_session):
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            # Request without Authorization header should fail
            response = await client.post(
                "/api/chat/message",
                json={
                    "tenant_id": "tenant-abc",
                    "message": "Hello",
                },
            )

            # Should be unauthorized (401 or 403 depending on auth implementation)
            assert response.status_code in (401, 403)
