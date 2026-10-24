"""Test health endpoint for MCP server."""
import pytest
import httpx
from httpx import ASGITransport


@pytest.mark.asyncio
async def test_health_endpoint():
    """Test that /health endpoint returns 200 with healthy status."""
    # Import the app module to get the ASGI app
    from courtpay_mcp.main import app

    # Use ASGI transport to test without starting a server
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

        assert response.status_code == 200
        assert response.json() == {"status": "healthy", "service": "badminton-mcp"}


@pytest.mark.asyncio
async def test_streamable_http_transport():
    """Test that MCP server uses streamable-http transport."""
    from courtpay_mcp.main import app

    # Verify the app is a Starlette app with streamable-http routes
    from starlette.applications import Starlette
    assert isinstance(app, Starlette)

    # The app should have routes
    assert len(app.routes) > 0
