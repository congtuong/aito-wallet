"""The wire contract: every JSON response under ``/api`` wears the envelope.

`tests/conftest.py` unwraps ``Response.json`` so the rest of the suite keeps
asserting payloads. This file reads the raw body instead, which is the only
place the transport shape is checked.

    success  {"ok": true,  "data": …}
    failure  {"ok": false, "error": {"code": …, "message": …, "fields": …}}
"""

from __future__ import annotations

import uuid

import pytest
from starlette.requests import Request
from starlette.responses import Response

from courtpay.shared.envelope import _is_api_json, is_enveloped
from tests.conftest import raw_json


async def _login(async_client, email: str, password: str):
    return await async_client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )


@pytest.mark.asyncio
async def test_success_body_is_wrapped_once(async_client, verified_user_headers):
    response = await async_client.get("/api/tenants", headers=verified_user_headers)

    assert response.status_code == 200, response.text
    body = raw_json(response)
    assert body["ok"] is True
    assert isinstance(body["data"], list)
    assert "data" in body and "ok" in body
    # The payload is not double-wrapped.
    assert "ok" not in body["data"][0] if body["data"] else True


@pytest.mark.asyncio
async def test_error_body_carries_a_stable_code(async_client):
    response = await _login(
        async_client, f"nobody-{uuid.uuid4()}@example.com", "wrongpass123"
    )

    assert response.status_code == 401
    body = raw_json(response)
    assert body["ok"] is False
    assert body["error"]["code"] == "Invalid email or password"
    assert body["error"]["message"] == "Invalid email or password"
    assert body["error"].get("fields") is None


@pytest.mark.asyncio
async def test_validation_error_lists_the_fields(async_client):
    response = await async_client.post(
        "/api/auth/login", json={"email": "not-an-email"}
    )

    assert response.status_code == 422
    body = raw_json(response)
    assert body["ok"] is False
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["fields"]
    assert any("email" in field["loc"] for field in body["error"]["fields"])


@pytest.mark.asyncio
async def test_unknown_api_route_is_enveloped(async_client):
    response = await async_client.get("/api/does-not-exist")

    assert response.status_code == 404
    body = raw_json(response)
    assert body["ok"] is False
    assert body["error"]["code"] == "Not Found"


@pytest.mark.asyncio
async def test_non_api_paths_stay_raw(async_client):
    response = await async_client.get("/health")

    assert response.status_code == 200
    assert raw_json(response) == {"status": "ok"}


def _request(path: str) -> Request:
    return Request({"type": "http", "method": "GET", "path": path, "headers": []})


def test_calendar_and_empty_bodies_are_not_wrapped():
    calendar = Response(content="BEGIN:VCALENDAR", media_type="text/calendar")
    assert _is_api_json(_request("/api/tenants/x/events.ics"), calendar) is False

    empty = Response(status_code=204)
    assert _is_api_json(_request("/api/tenants"), empty) is False

    json_ok = Response(content="{}", media_type="application/json")
    assert _is_api_json(_request("/api/tenants"), json_ok) is True
    assert _is_api_json(_request("/health"), json_ok) is False


def test_a_payload_that_merely_has_an_ok_key_is_still_wrapped():
    """``{"ok": true}`` as business data is not the envelope."""
    assert is_enveloped({"ok": True}) is False
    assert is_enveloped({"ok": True, "data": []}) is True
    assert is_enveloped({"ok": False, "error": {"code": "x", "message": "y"}}) is True
    assert is_enveloped({"ok": False}) is False
    assert is_enveloped([1, 2]) is False

@pytest.mark.asyncio
async def test_every_api_route_answers_with_the_envelope(async_client):
    """Sweep the whole surface: no /api route may answer a bare body.

    Each route is called once without credentials (or params), which is
    enough to reach *some* response for all of them: 401/403/404/422 are
    enveloped just like a success. The only documented exceptions are the
    non-JSON endpoints — the iCal feed and the OAuth redirects.
    """
    from courtpay.main import app

    non_json_ok = ("/api/tenants/{tenant_id}/events.ics",)
    checked = 0

    for route in app.routes:
        path = getattr(route, "path", "")
        if not path.startswith("/api"):
            continue
        methods = set(getattr(route, "methods", set()) or set())
        method = "GET" if "GET" in methods else sorted(methods)[0]

        response = await async_client.request(method, path)
        content_type = response.headers.get("content-type", "")

        if "application/json" not in content_type:
            assert path in non_json_ok or response.status_code in (301, 302, 307, 308), (
                path,
                response.status_code,
                content_type,
            )
            continue

        body = raw_json(response)
        assert isinstance(body, dict) and body.get("ok") in (True, False), (
            path,
            body,
        )
        if body["ok"] is False:
            assert body["error"]["code"], (path, body)
        checked += 1

    assert checked > 50, f"only {checked} /api routes actually answered JSON"

@pytest.mark.asyncio
async def test_unhandled_error_is_enveloped_without_leaking_the_exception():
    """A crash answers ``internal_error``, not a stack trace or a bare 500."""
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    from courtpay.shared.envelope import install_error_handlers

    probe = FastAPI()
    install_error_handlers(probe)

    @probe.get("/api/probe-boom")
    async def _boom():
        raise RuntimeError("secret detail")

    async with AsyncClient(
        transport=ASGITransport(app=probe, raise_app_exceptions=False),
        base_url="http://test",
    ) as client:
        response = await client.get("/api/probe-boom")

    assert response.status_code == 500
    body = raw_json(response)
    assert body["ok"] is False
    assert body["error"]["code"] == "internal_error"
    assert "secret detail" not in body["error"]["message"]
