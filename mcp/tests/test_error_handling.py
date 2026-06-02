"""Tests to ensure that MCP tool execution errors and JSON-RPC errors return HTTP 200 OK."""
import uuid
import pytest
from unittest.mock import AsyncMock, patch
import httpx
from httpx import ASGITransport
from http import HTTPStatus

from mcp.types import JSONRPCError, JSONRPCResponse, ErrorData
from app.main import StreamableHTTPServerTransport


def test_patched_create_json_response_does_not_override_status_code():
    """Verify that JSON-RPC errors and tool execution errors do not get their status code overridden to 400."""
    transport = StreamableHTTPServerTransport(mcp_session_id="test-session")

    # 1. Test standard JSONRPCError
    error_msg = JSONRPCError(
        jsonrpc="2.0",
        id=1,
        error=ErrorData(code=-32603, message="Internal error")
    )
    
    # Under the original monkeypatch, this would return a Response with status 400.
    # We want it to remain HTTPStatus.OK (200).
    response = transport._create_json_response(error_msg, status_code=HTTPStatus.OK)
    assert response.status_code == 200

    # 2. Test JSONRPCResponse representing a tool execution error (isError = True)
    tool_error_msg = JSONRPCResponse(
        jsonrpc="2.0",
        id=1,
        result={
            "isError": True,
            "content": []
        }
    )
    response = transport._create_json_response(tool_error_msg, status_code=HTTPStatus.OK)
    assert response.status_code == 200

    # 3. Test normal successful response remains 200
    success_msg = JSONRPCResponse(
        jsonrpc="2.0",
        id=1,
        result={
            "isError": False,
            "content": []
        }
    )
    response = transport._create_json_response(success_msg, status_code=HTTPStatus.OK)
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_tool_call_error_returns_200_ok_integration():
    """Test that a failed tool call via the streamable-http POST endpoint returns HTTP 200 OK with JSON-RPC error."""
    from app.main import app
    from app.config import settings

    original_key = settings.MCP_API_KEY
    settings.MCP_API_KEY = "test-secret-key"

    tenant_id = str(uuid.uuid4())
    member_id = str(uuid.uuid4())

    # We mock _validate_membership to pass auth
    transport = ASGITransport(app=app)
    with patch("app.middleware.ApiKeyMiddleware._validate_membership", new_callable=AsyncMock) as mock_validate:
        mock_validate.return_value = (tenant_id, member_id)

        # Run within Starlette's lifespan context to start the session manager task group
        async with app.router.lifespan_context(app):
            # Use base_url with localhost:8002 to satisfy DNS rebinding protection checks in transport security
            async with httpx.AsyncClient(transport=transport, base_url="http://localhost:8002") as client:
                # 1. First establish session using initialize method
                init_payload = {
                    "jsonrpc": "2.0",
                    "id": "1",
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "test-client", "version": "1.0"}
                    }
                }

                headers = {
                    "X-MCP-API-Key": "test-secret-key",
                    "X-Tenant-Id": tenant_id,
                    "X-Member-Id": member_id,
                    "Accept": "application/json",
                    "Content-Type": "application/json"
                }

                init_response = await client.post(
                    "/mcp",
                    json=init_payload,
                    headers=headers,
                )

                assert init_response.status_code == 200
                session_id = init_response.headers.get("mcp-session-id")
                assert session_id is not None

                # 2. Call a tool we know will fail (e.g. get_balance with invalid name)
                tool_payload = {
                    "jsonrpc": "2.0",
                    "id": "2",
                    "method": "tools/call",
                    "params": {
                        "name": "get_balance",
                        "arguments": {
                            "name": "NonExistentName"
                        }
                    }
                }

                response = await client.post(
                    "/mcp",
                    json=tool_payload,
                    headers={**headers, "mcp-session-id": session_id},
                )

                print("RESPONSE STATUS CODE:", response.status_code)
                print("RESPONSE TEXT:", response.text)

                # Check status code is 200 OK
                assert response.status_code == 200

                # The response body should be a valid JSON-RPC error or a tool result with isError
                data = response.json()
                assert "jsonrpc" in data
                
                # Since get_balance throws ValueError, FastMCP wraps it in a ToolError,
                # which might map to JSON-RPC error or JSONRPCResponse with isError=True in the result.
                if "error" in data:
                    assert "message" in data["error"]
                elif "result" in data:
                    assert data["result"].get("isError") is True

    settings.MCP_API_KEY = original_key
