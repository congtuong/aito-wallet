"""Tests for Telegram webhook endpoint (TDD - RED phase)."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from courtpay_agents.main import app
from courtpay_agents.config import Settings


@pytest.fixture
def client():
    """FastAPI TestClient fixture."""
    return TestClient(app)


@pytest.fixture
def mock_app():
    """Mock Application instance for python-telegram-bot."""
    mock_application = MagicMock()
    mock_application.bot = MagicMock()
    mock_application.update_queue = AsyncMock()
    return mock_application


@pytest.mark.asyncio
async def test_webhook_returns_400_if_polling_mode(client):
    """Should return HTTP 400 if bot is not in webhook mode."""
    with patch("courtpay_agents.routers.telegram.settings", MagicMock(spec=Settings)) as mock_settings:
        mock_settings.TELEGRAM_MODE = "polling"
        mock_settings.TELEGRAM_WEBHOOK_SECRET = "secret"

        response = client.post(
            "/api/telegram/webhook",
            json={"update_id": 12345},
            headers={"X-Telegram-Bot-Api-Secret-Token": "secret"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "not configured in webhook mode" in response.json()["error"]["message"]


@pytest.mark.asyncio
async def test_webhook_returns_403_if_invalid_secret_token(client):
    """Should return HTTP 403 if the secret token header is missing or incorrect."""
    with patch("courtpay_agents.routers.telegram.settings", MagicMock(spec=Settings)) as mock_settings:
        mock_settings.TELEGRAM_MODE = "webhook"
        mock_settings.TELEGRAM_WEBHOOK_SECRET = "very-secure-secret"

        # Missing header
        response1 = client.post(
            "/api/telegram/webhook",
            json={"update_id": 12345}
        )
        assert response1.status_code == status.HTTP_403_FORBIDDEN
        assert "Invalid webhook secret token" in response1.json()["error"]["message"]

        # Incorrect header
        response2 = client.post(
            "/api/telegram/webhook",
            json={"update_id": 12345},
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"}
        )
        assert response2.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.asyncio
async def test_webhook_returns_503_if_bot_not_initialized(client):
    """Should return HTTP 503 if the bot application is not initialized."""
    with patch("courtpay_agents.routers.telegram.settings", MagicMock(spec=Settings)) as mock_settings, \
         patch("courtpay_agents.routers.telegram.get_telegram_application", return_value=None):
        mock_settings.TELEGRAM_MODE = "webhook"
        mock_settings.TELEGRAM_WEBHOOK_SECRET = "secret"

        response = client.post(
            "/api/telegram/webhook",
            json={"update_id": 12345},
            headers={"X-Telegram-Bot-Api-Secret-Token": "secret"}
        )

        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert "bot application is not initialized" in response.json()["error"]["message"]


@pytest.mark.asyncio
async def test_webhook_success_places_update_in_queue(client, mock_app):
    """Should return HTTP 200 and place update in the queue if all checks pass."""
    with patch("courtpay_agents.routers.telegram.settings", MagicMock(spec=Settings)) as mock_settings, \
         patch("courtpay_agents.routers.telegram.get_telegram_application", return_value=mock_app), \
         patch("courtpay_agents.routers.telegram.Update") as mock_update_class:

        mock_settings.TELEGRAM_MODE = "webhook"
        mock_settings.TELEGRAM_WEBHOOK_SECRET = "secret"

        mock_update = MagicMock()
        mock_update_class.de_json.return_value = mock_update

        response = client.post(
            "/api/telegram/webhook",
            json={"update_id": 12345, "message": {"text": "hello"}},
            headers={"X-Telegram-Bot-Api-Secret-Token": "secret"}
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {"ok": True, "data": {"status": "ok"}}

        # Verify it converted JSON to Update object
        mock_update_class.de_json.assert_called_once_with(data={"update_id": 12345, "message": {"text": "hello"}}, bot=mock_app.bot)

        # Verify it enqueued the update
        mock_app.update_queue.put.assert_called_once_with(mock_update)


@pytest.mark.asyncio
async def test_webhook_refuses_to_process_without_configured_secret(client):
    """Webhook mode without a secret fails closed instead of trusting updates."""
    with patch("courtpay_agents.routers.telegram.settings", MagicMock(spec=Settings)) as mock_settings, \
         patch("courtpay_agents.routers.telegram.get_telegram_application") as mock_get_app:
        mock_settings.TELEGRAM_MODE = "webhook"
        mock_settings.TELEGRAM_WEBHOOK_SECRET = None

        response = client.post(
            "/api/telegram/webhook",
            json={"update_id": 12345, "message": {"text": "hello"}},
            headers={"X-Telegram-Bot-Api-Secret-Token": "anything"},
        )

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert "secret is not configured" in response.json()["error"]["message"]
        mock_get_app.assert_not_called()
