"""Exercise the real adapter up to its outbound HTTP boundary."""

import json
import os
from collections import deque

import httpx
import pytest

# Settings are loaded once, when the first test module imports the server.
os.environ["MCP_API_KEY"] = "mcp-test-only-credential-32-characters"
os.environ["SERVICE_API_KEY"] = "backend-test-only-credential"
os.environ["BACKEND_URL"] = "https://backend.test"

TENANT = "11111111-1111-4111-8111-111111111111"
ACTOR = "22222222-2222-4222-8222-222222222222"
OTHER = "33333333-3333-4333-8333-333333333333"
EXPENSE = "44444444-4444-4444-8444-444444444444"
ROOT = f"/api/tenants/{TENANT}"


@pytest.fixture
def actor():
    from courtpay_mcp.tenant_context import member_id_var, tenant_id_var

    tenant = tenant_id_var.set(TENANT)
    member = member_id_var.set(ACTOR)
    try:
        yield
    finally:
        member_id_var.reset(member)
        tenant_id_var.reset(tenant)


@pytest.fixture
def headers():
    return {
        "X-MCP-API-Key": os.environ["MCP_API_KEY"],
        "X-Tenant-Id": TENANT,
        "X-Member-Id": ACTOR,
    }


@pytest.fixture(autouse=True)
async def expect(monkeypatch):
    """Queue matching requests; fail on any extra, missing or mis-scoped call."""
    from courtpay_mcp import backend

    pending = deque()

    def enqueue(method, path, data, *, params=None, body=None):
        pending.append((method, path, params, body, data))

    async def handle(request):
        assert pending, f"Unexpected {request.method} {request.url}"
        method, path, params, body, data = pending.popleft()
        assert (request.method, request.url.path) == (method, path)
        assert request.url.params == httpx.QueryParams(params)
        assert (json.loads(request.content) if request.content else None) == body
        assert request.headers["X-Service-Key"] == os.environ["SERVICE_API_KEY"]
        assert request.headers["X-Tenant-Id"] == TENANT
        assert request.headers["X-Member-Id"] == ACTOR
        assert "X-MCP-API-Key" not in request.headers
        if isinstance(data, httpx.HTTPError):
            raise data
        if isinstance(data, httpx.Response):
            return data
        return httpx.Response(200, json={"ok": True, "data": data})

    async with httpx.AsyncClient(
        base_url=os.environ["BACKEND_URL"], transport=httpx.MockTransport(handle)
    ) as client:
        monkeypatch.setattr(backend, "_client", client)
        yield enqueue
    assert not pending, f"Expected backend requests not made: {list(pending)}"


@pytest.fixture
def resolve(expect):
    def member(name, member_id):
        expect(
            "GET", f"{ROOT}/members/resolve", {"id": member_id, "name": name},
            params={"name": name},
        )

    return member
