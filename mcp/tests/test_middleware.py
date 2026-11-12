"""Test API key and tenant validation middleware for MCP server."""
import uuid
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from httpx import ASGITransport


# --- API Key Tests ---


@pytest.mark.asyncio
async def test_health_endpoint_bypasses_auth():
    """Test that /health endpoint works without API key."""
    from courtpay_mcp.main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

        assert response.status_code == 200
        assert response.json() == {"status": "healthy", "service": "badminton-mcp"}


@pytest.mark.asyncio
async def test_request_without_api_key_returns_401():
    """Test that request without X-MCP-API-Key header returns 401."""
    from courtpay_mcp.main import app

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/mcp/")

        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}


@pytest.mark.asyncio
async def test_request_with_wrong_api_key_returns_401():
    """Test that request with wrong X-MCP-API-Key header returns 401."""
    from courtpay_mcp.main import app
    from courtpay_mcp.config import settings

    original_key = settings.MCP_API_KEY
    settings.MCP_API_KEY = "test-secret-key"

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/mcp/",
            headers={"X-MCP-API-Key": "wrong-key"},
        )

        assert response.status_code == 401
        assert response.json() == {"error": "Unauthorized"}

    settings.MCP_API_KEY = original_key


# --- Tenant Header Validation Tests ---


@pytest.mark.asyncio
async def test_mcp_request_without_tenant_context_passes_through():
    """Test that MCP endpoint without tenant headers passes through.

    Tenant context is optional at the middleware level — initial AGUI
    connections won't have it. Tools enforce isolation via get_tenant_id().
    """
    from courtpay_mcp.main import app
    from courtpay_mcp.config import settings

    original_key = settings.MCP_API_KEY
    settings.MCP_API_KEY = "test-secret-key"

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/mcp/",
            headers={"X-MCP-API-Key": "test-secret-key"},
        )

        # Should NOT be 401 (API key is valid) — passes through
        assert response.status_code != 401

    settings.MCP_API_KEY = original_key


@pytest.mark.asyncio
async def test_mcp_request_invalid_tenant_uuid_passes_without_context():
    """Test that MCP endpoint with non-existent tenant passes without context.

    Invalid tenants result in no context vars being set (not a 403).
    Tools that need tenant context will raise RuntimeError.
    """
    from courtpay_mcp.main import app
    from courtpay_mcp.config import settings

    original_key = settings.MCP_API_KEY
    settings.MCP_API_KEY = "test-secret-key"

    fake_tenant = str(uuid.uuid4())
    fake_member = str(uuid.uuid4())

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/mcp/",
            headers={
                "X-MCP-API-Key": "test-secret-key",
                "X-Tenant-Id": fake_tenant,
                "X-Member-Id": fake_member,
            },
        )

        # Should NOT be 401 (API key is valid)
        assert response.status_code != 401

    settings.MCP_API_KEY = original_key


@pytest.mark.asyncio
async def test_mcp_request_malformed_tenant_uuid_passes_without_context():
    """Test that MCP endpoint with malformed UUID passes without context."""
    from courtpay_mcp.main import app
    from courtpay_mcp.config import settings

    original_key = settings.MCP_API_KEY
    settings.MCP_API_KEY = "test-secret-key"

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(
            "/mcp/",
            headers={
                "X-MCP-API-Key": "test-secret-key",
                "X-Tenant-Id": "not-a-uuid",
                "X-Member-Id": str(uuid.uuid4()),
            },
        )

        # Should NOT be 401 (API key is valid)
        assert response.status_code != 401

    settings.MCP_API_KEY = original_key


@pytest.mark.asyncio
async def test_mcp_request_with_valid_tenant_succeeds():
    """Test that MCP endpoint with valid tenant passes middleware."""
    from courtpay_mcp.main import app
    from courtpay_mcp.config import settings

    original_key = settings.MCP_API_KEY
    settings.MCP_API_KEY = "test-secret-key"

    tenant_id = str(uuid.uuid4())
    member_id = str(uuid.uuid4())

    transport = ASGITransport(app=app)
    with patch("courtpay_mcp.middleware.ApiKeyMiddleware._validate_membership", new_callable=AsyncMock) as mock_validate:
        mock_validate.return_value = (tenant_id, member_id)

        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/mcp/",
                headers={
                    "X-MCP-API-Key": "test-secret-key",
                    "X-Tenant-Id": tenant_id,
                    "X-Member-Id": member_id,
                },
            )

            # Should NOT be 401, 400, or 403
            assert response.status_code not in (401, 400, 403)
            mock_validate.assert_called_once_with(tenant_id, member_id)

    settings.MCP_API_KEY = original_key


# --- Tenant Context Isolation Tests ---


@pytest.mark.asyncio
async def test_tenant_context_vars_set_after_validation():
    """Test that context vars are set after middleware validates tenant."""
    from courtpay_mcp.tenant_context import tenant_id_var, member_id_var
    from courtpay_mcp.middleware import ApiKeyMiddleware
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    captured_tenant = None
    captured_member = None

    async def capture_handler(request):
        nonlocal captured_tenant, captured_member
        captured_tenant = tenant_id_var.get()
        captured_member = member_id_var.get()
        return JSONResponse({"ok": True})

    test_app = Starlette(routes=[Route("/mcp/test", capture_handler)])
    test_app.add_middleware(ApiKeyMiddleware)

    from courtpay_mcp.config import settings
    original_key = settings.MCP_API_KEY
    settings.MCP_API_KEY = "test-secret-key"

    tenant_id = str(uuid.uuid4())
    member_id = str(uuid.uuid4())

    transport = ASGITransport(app=test_app)
    with patch("courtpay_mcp.middleware.ApiKeyMiddleware._validate_membership", new_callable=AsyncMock) as mock_validate:
        mock_validate.return_value = (tenant_id, member_id)

        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(
                "/mcp/test",
                headers={
                    "X-MCP-API-Key": "test-secret-key",
                    "X-Tenant-Id": tenant_id,
                    "X-Member-Id": member_id,
                },
            )

            assert response.status_code == 200
            assert captured_tenant == tenant_id
            assert captured_member == member_id

    settings.MCP_API_KEY = original_key


@pytest.mark.asyncio
async def test_tenant_id_not_in_tool_schemas():
    """Verify tenant_id is NOT exposed in any MCP tool input schema.

    This is the core security guarantee: the LLM cannot pass tenant_id
    as a parameter, even through prompt injection.
    """
    from courtpay_mcp.main import mcp

    tools = mcp._tool_manager.list_tools()
    for tool in tools:
        schema = tool.parameters
        if schema:
            properties = schema.get("properties", {})
            assert "tenant_id" not in properties, (
                f"Tool '{tool.name}' should NOT have tenant_id parameter. "
                f"Tenant context must come from middleware, not tool arguments."
            )


def test_member_scoped_token_is_not_an_account_subject():
    """A PIN ("ghost") token must not resolve a user identity here.

    Its ``sub`` is the linked account id, so accepting it would grant
    whichever membership the lookup finds first — wider than the session
    it actually proves.
    """
    import jwt

    from courtpay_mcp.config import settings
    from courtpay_mcp.middleware import ApiKeyMiddleware

    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "ghost": True, "exp": 9999999999},
        settings.JWT_SECRET,
        algorithm="HS256",
    )
    assert ApiKeyMiddleware._decode_jwt_subject(token) is None


def test_account_token_still_resolves_the_subject():
    """The positive control: a normal account token keeps working."""
    import jwt

    from courtpay_mcp.config import settings
    from courtpay_mcp.middleware import ApiKeyMiddleware

    subject = str(uuid.uuid4())
    token = jwt.encode(
        {"sub": subject, "exp": 9999999999},
        settings.JWT_SECRET,
        algorithm="HS256",
    )
    assert ApiKeyMiddleware._decode_jwt_subject(token) == subject
