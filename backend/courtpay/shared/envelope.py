"""Every JSON response under ``/api`` wears one envelope.

Before this, the API had three shapes: a bare object, a bare list, and
``{"detail": …}`` on failure — the client had to know which endpoint
answered which way. Now:

    success  {"ok": true,  "data": <the payload>}
    failure  {"ok": false, "error": {"code": "...", "message": "...", "fields": [...]}}

``error.code`` is the stable discriminator the frontend branches on
(``email_taken``, ``pin_required``, ``email_not_verified``, …) — it is the
old ``detail`` string, so existing client checks keep working; ``message``
is the human sentence, and ``fields`` carries the per-field 422 list.

Excluded on purpose:

- anything outside ``/api`` (``/health``, ``/openapi.json``, ``/docs``) —
  infra reads those;
- non-JSON responses (``text/calendar`` for the iCal feed, files, 204);
- ``/api/webhooks/**`` — the payment provider owns that contract. SePay only
  counts a delivery as delivered when the body is *exactly*
  ``{"success": true}``; wrapping it made every real transaction look failed
  while the test suite (which unwraps ``Response.json``) stayed green.
"""

from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as SATimeoutError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)

API_PREFIX = "/api"

EXCLUDED_PATHS: tuple[str, ...] = ()
# Provider-facing endpoints: their body shape is part of someone else's
# protocol, not ours.
EXCLUDED_PREFIXES: tuple[str, ...] = ("/api/webhooks/",)


def envelope(data: Any, *, meta: dict[str, Any] | None = None) -> dict[str, Any]:
    """Wrap a success payload."""
    body: dict[str, Any] = {"ok": True, "data": data}
    if meta:
        body["meta"] = meta
    return body


def error_envelope(
    *,
    code: str,
    message: str,
    fields: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Wrap a failure. ``code`` is the stable discriminator."""
    error: dict[str, Any] = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return {"ok": False, "error": error}


def is_enveloped(payload: Any) -> bool:
    """True when *payload* already is the envelope (a handler opted in).

    A route that happens to return ``{"ok": true}`` as its own data is not
    the envelope: the shape needs the ``data`` (or ``error``) member too.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("ok"), bool):
        return False
    if payload["ok"]:
        return "data" in payload and "error" not in payload
    return "error" in payload and "data" not in payload


def _is_api_json(request: Request, response: Response) -> bool:
    """True when this request/response pair belongs in the envelope."""
    if not request.url.path.startswith(API_PREFIX + "/"):
        return False
    if request.url.path in EXCLUDED_PATHS:
        return False
    if request.url.path.startswith(EXCLUDED_PREFIXES):
        return False
    if response.status_code in (204, 304):
        return False
    media_type = (response.headers.get("content-type") or "").split(";")[0].strip()
    return media_type == "application/json"


class ApiEnvelopeMiddleware(BaseHTTPMiddleware):
    """Wrap every successful JSON response under ``/api``."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        if not _is_api_json(request, response):
            return response

        body = b""
        async for chunk in response.body_iterator:  # type: ignore[attr-defined]
            body += chunk

        if not body:
            # An empty 2xx JSON body has no payload to wrap.
            return JSONResponse(
                status_code=response.status_code,
                content=envelope(None),
                headers=_passthrough_headers(response),
            )

        try:
            payload = json.loads(body)
        except json.JSONDecodeError:  # pragma: no cover - defensive
            return Response(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.headers.get("content-type"),
            )

        # Already wrapped — an error handler produced `{ok:false, error}`,
        # or a route opted in itself. Leave it alone; wrapping twice turns
        # a failure into a success whose payload is the failure.
        if is_enveloped(payload):
            return Response(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type="application/json",
            )

        return JSONResponse(
            status_code=response.status_code,
            content=envelope(payload),
            headers=_passthrough_headers(response),
        )


def _passthrough_headers(response: Response) -> dict[str, str]:
    """Headers worth keeping when the body is re-serialised."""
    keep = ("retry-after", "location", "x-request-id")
    return {
        key: value for key, value in response.headers.items() if key.lower() in keep
    }


def _error_code_from_detail(
    detail: Any,
) -> tuple[str, str, list[dict[str, Any]] | None]:
    """Split an ``HTTPException.detail`` into (code, message, fields)."""
    if isinstance(detail, list):
        return "validation_error", "Request validation failed", detail
    if isinstance(detail, dict):
        code = str(detail.get("code") or "http_error")
        message = str(detail.get("message") or code)
        return code, message, detail.get("fields")
    text = str(detail) if detail is not None else "Request failed"
    return text, text, None


def install_error_handlers(app: FastAPI) -> None:
    """Every error under ``/api`` answers the same envelope."""

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError):
        fields = []
        for error in exc.errors():
            fields.append(
                {
                    "loc": ".".join(str(part) for part in error.get("loc", ())),
                    "message": error.get("msg", "Invalid value"),
                }
            )
        first = fields[0]["message"] if fields else "Request validation failed"
        return JSONResponse(
            status_code=422,
            content=error_envelope(
                code="validation_error", message=first, fields=fields
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        code, message, fields = _error_code_from_detail(exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content=error_envelope(code=code, message=message, fields=fields),
            headers=getattr(exc, "headers", None) or None,
        )

    @app.exception_handler(SATimeoutError)
    async def _db_pool_exhausted(request: Request, exc: SATimeoutError):
        # ``QueuePool`` gave up waiting for a free connection. That is load,
        # not a bug in the caller: answer 503 with Retry-After so clients
        # back off instead of treating it as an internal error.
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        logger.warning(
            "Database pool exhausted on %s (request_id=%s)",
            request.url.path,
            request_id,
        )
        return JSONResponse(
            status_code=503,
            content=error_envelope(
                code="database_busy",
                message="The service is busy. Please retry shortly.",
            ),
            headers={"retry-after": "2", "x-request-id": request_id},
        )

    @app.exception_handler(OperationalError)
    async def _db_unavailable(request: Request, exc: OperationalError):
        # A connection-level failure (database restarting, network gone).
        # Surfacing it as 503 matches what the client should do: retry.
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        logger.warning(
            "Database unavailable on %s (request_id=%s): %s",
            request.url.path,
            request_id,
            exc,
        )
        return JSONResponse(
            status_code=503,
            content=error_envelope(
                code="database_unavailable",
                message="The database is unavailable. Please retry shortly.",
            ),
            headers={"retry-after": "5", "x-request-id": request_id},
        )

    @app.exception_handler(Exception)
    async def _unhandled_error(request: Request, exc: Exception):
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        logger.exception(
            "Unhandled error on %s (request_id=%s)", request.url.path, request_id
        )
        return JSONResponse(
            status_code=500,
            content=error_envelope(
                code="internal_error",
                message="Internal server error",
            ),
            headers={"x-request-id": request_id},
        )
