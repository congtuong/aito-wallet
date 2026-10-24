"""Tests that MCP tool execution errors and JSON-RPC errors return HTTP 200 OK.

v2 no longer exposes the internal `_create_json_response` monkeypatch surface on
`StreamableHTTPServerTransport` (that class is gone in v2 — replaced by
`StreamableHTTPSessionManager`). v2's `json_response=True` kwarg on
`streamable_http_app()` returns the tool result JSON only after execution, so
the old "force JSON mode + override status code" patch is unnecessary.

We keep the integration test that asserts the public contract: a failing tool
call returns HTTP 200 OK with either a JSON-RPC error or a result whose
`isError` flag is true.
"""
import uuid
import pytest
from unittest.mock import AsyncMock, patch
import httpx
from httpx import ASGITransport

from courtpay_mcp.main import app
from courtpay_mcp.config import settings


@pytest.mark.asyncio
async def test_tool_call_error_returns_200_ok_integration():
    """Test that a failed tool call via the streamable-http POST endpoint returns HTTP 200 OK with JSON-RPC error."""
    from courtpay_mcp.middleware import ApiKeyMiddleware

    original_key = settings.MCP_API_KEY
    settings.MCP_API_KEY = "test-secret-key"

    tenant_id = str(uuid.uuid4())
    member_id = str(uuid.uuid4())

    transport = ASGITransport(app=app)
    with patch.object(ApiKeyMiddleware, "_validate_membership", new_callable=AsyncMock) as mock_validate:
        mock_validate.return_value = (tenant_id, member_id)

        # Run within Starlette's lifespan context to start the session manager task group.
        # In v2, streamable_http_app() returns a Starlette app whose own lifespan already
        # drives the session manager (mcp._lowlevel_server._session_manager.run()).
        async with app.router.lifespan_context(app):
            # base_url uses 127.0.0.1 to satisfy v2's default DNS rebinding protection.
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8002") as client:
                init_payload = {
                    "jsonrpc": "2.0",
                    "id": "1",
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "test-client", "version": "1.0"},
                    },
                }

                headers = {
                    "X-MCP-API-Key": "test-secret-key",
                    "X-Tenant-Id": tenant_id,
                    "X-Member-Id": member_id,
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                }

                init_response = await client.post("/mcp", json=init_payload, headers=headers)
                assert init_response.status_code == 200
                session_id = init_response.headers.get("mcp-session-id")
                assert session_id is not None

                tool_payload = {
                    "jsonrpc": "2.0",
                    "id": "2",
                    "method": "tools/call",
                    "params": {
                        "name": "get_balance",
                        "arguments": {"name": "NonExistentName"},
                    },
                }

                response = await client.post(
                    "/mcp",
                    json=tool_payload,
                    headers={**headers, "mcp-session-id": session_id},
                )

                # Contract: tool execution errors return HTTP 200 OK (not 400).
                # The body is either a JSON-RPC error or a result with isError=True.
                assert response.status_code == 200
                data = response.json()
                assert "jsonrpc" in data
                if "error" in data:
                    assert "message" in data["error"]
                elif "result" in data:
                    assert data["result"].get("isError") is True

    settings.MCP_API_KEY = original_key
