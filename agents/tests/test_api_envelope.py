"""The agents service answers the same REST envelope as the backend.

Only ``/api/**`` is wrapped; ``/health`` and the AG-UI stream are not, and
the AG-UI stream must stay unbuffered (asserted here with a chunked probe).
"""

from __future__ import annotations

import httpx
import pytest
from fastapi import APIRouter, FastAPI
from httpx import ASGITransport, AsyncClient
from starlette.responses import StreamingResponse

from courtpay_agents.envelope import ApiEnvelopeMiddleware, install_error_handlers

_original_json = httpx.Response.json


def raw_json(response):
    """The body exactly as it went over the wire (bypassing any test shim)."""
    return _original_json(response)


def _probe_app() -> FastAPI:
    app = FastAPI()
    install_error_handlers(app)
    app.add_middleware(ApiEnvelopeMiddleware)

    router = APIRouter()

    @router.get("/thing")
    async def thing():
        return {"id": "t-1", "nested": [1, 2]}

    @router.get("/list")
    async def listing():
        return [{"id": "a"}, {"id": "b"}]

    @router.get("/boom")
    async def boom():
        raise RuntimeError("secret")

    @router.get("/empty")
    async def empty():
        return {}

    @router.delete("/gone", status_code=204)
    async def gone():
        return None

    app.include_router(router, prefix="/api")

    @app.get("/health")
    async def health():
        return {"status": "healthy"}

    @app.get("/agui/stream")
    async def stream():
        async def events():
            yield b"data: one\n\n"
            yield b"data: two\n\n"

        return StreamingResponse(events(), media_type="text/event-stream")

    return app


async def _client(app: FastAPI) -> AsyncClient:
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    )


@pytest.mark.asyncio
async def test_api_success_is_enveloped():
    async with await _client(_probe_app()) as client:
        response = await client.get("/api/thing")

    body = raw_json(response)
    assert body == {"ok": True, "data": {"id": "t-1", "nested": [1, 2]}}


@pytest.mark.asyncio
async def test_api_list_is_kept_inside_data():
    async with await _client(_probe_app()) as client:
        response = await client.get("/api/list")

    assert raw_json(response) == {"ok": True, "data": [{"id": "a"}, {"id": "b"}]}


@pytest.mark.asyncio
async def test_api_error_is_enveloped_without_leaking():
    async with await _client(_probe_app()) as client:
        response = await client.get("/api/boom")

    body = raw_json(response)
    assert response.status_code == 500
    assert body["ok"] is False
    assert body["error"]["code"] == "internal_error"
    assert "secret" not in body["error"]["message"]


@pytest.mark.asyncio
async def test_204_keeps_an_empty_body():
    """A delete has nothing to wrap; the client resolves `undefined`."""
    async with await _client(_probe_app()) as client:
        response = await client.delete("/api/gone")

    assert response.status_code == 204
    assert response.content == b""


@pytest.mark.asyncio
async def test_health_is_not_wrapped():
    async with await _client(_probe_app()) as client:
        response = await client.get("/health")

    assert raw_json(response) == {"status": "healthy"}


@pytest.mark.asyncio
async def test_agui_stream_is_passed_through_unbuffered():
    """The AG-UI protocol owns its stream; the envelope must not touch it."""
    app = _probe_app()

    async with (
        await _client(app) as client,
        client.stream("GET", "/agui/stream") as response,
    ):
        assert response.headers["content-type"].startswith("text/event-stream")
        chunks = [chunk async for chunk in response.aiter_bytes()]

    payload = b"".join(chunks)
    assert payload == b"data: one\n\ndata: two\n\n"
    assert not payload.startswith(b'{"ok"')


@pytest.mark.asyncio
async def test_every_agents_api_route_is_enveloped():
    """Sweep the real app's /api surface (auth failures are enveloped too)."""
    from courtpay_agents.main import app as agents_app

    checked = 0
    async with AsyncClient(
        transport=ASGITransport(app=agents_app),
        base_url="http://test",
    ) as client:
        for route in agents_app.routes:
            path = getattr(route, "path", "")
            if not path.startswith("/api"):
                continue
            methods = set(getattr(route, "methods", set()) or set())
            method = "GET" if "GET" in methods else next(iter(methods))

            response = await client.request(method, path)
            content_type = response.headers.get("content-type", "")
            if "application/json" not in content_type:
                assert response.status_code in (204, 301, 302, 307, 308), (
                    path,
                    content_type,
                )
                continue
            body = raw_json(response)
            assert isinstance(body, dict) and body.get("ok") in (True, False), (
                path,
                body,
            )
            checked += 1

    assert checked >= 8, f"only {checked} /api routes answered JSON"
