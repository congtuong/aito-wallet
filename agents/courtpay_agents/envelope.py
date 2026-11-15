"""The REST envelope for the agents service.

`courtpay_agents` answers two very different protocols from one FastAPI app:

- ``/api/**`` — our own REST surface (keys, chat, preferences, telegram),
  called by the web client. It must look like the backend API:
  ``{"ok": true, "data": …}`` / ``{"ok": false, "error": {code, message}}``.
- ``/agui``, ``/health`` — the AgentOS streaming protocol and infra probes.
  Those are **not** wrapped, and must not be buffered.

This is a pure ASGI middleware rather than ``BaseHTTPMiddleware``: the
envelope only ever touches ``/api`` requests, so the AG-UI event stream
keeps streaming byte-for-byte. (``BaseHTTPMiddleware`` pipes every response
through an internal stream, which is the classic way SSE starts arriving in
one lump.)
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

API_PREFIX = "/api/"


def envelope(data: Any) -> dict[str, Any]:
    return {"ok": True, "data": data}


def error_envelope(
    *,
    code: str,
    message: str,
    fields: list[dict[str, Any]] | dict[str, str] | None = None,
) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return {"ok": False, "error": error}


def _is_enveloped(payload: Any) -> bool:
    if not isinstance(payload, dict) or not isinstance(payload.get("ok"), bool):
        return False
    if payload["ok"]:
        return "data" in payload and "error" not in payload
    return "error" in payload and "data" not in payload


class ApiEnvelopeMiddleware:
    """Wrap JSON responses under ``/api``; pass every other path untouched."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or not scope.get("path", "").startswith(
            API_PREFIX
        ):
            await self.app(scope, receive, send)
            return

        status = 0
        headers: list[tuple[bytes, bytes]] = []
        body = b""

        async def _send(message):
            nonlocal status, headers, body
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = list(message.get("headers", []))
                return
            if message["type"] == "http.response.body":
                body += message.get("body", b"")
                if message.get("more_body"):
                    return
                await self._finish(status, headers, body, send)
                return
            await send(message)

        await self.app(scope, receive, _send)

    async def _finish(self, status, headers, body, send):
        content_type = dict(headers).get(b"content-type", b"").decode().split(";")[0]
        if status in (204, 304) or content_type != "application/json":
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": body})
            return

        try:
            payload = json.loads(body) if body else None
        except json.JSONDecodeError:  # pragma: no cover - defensive
            payload = None

        if _is_enveloped(payload):
            wrapped = body
        else:
            wrapped = json.dumps(envelope(payload)).encode()

        clean = [(k, v) for k, v in headers if k.lower() != b"content-length"]
        clean.append((b"content-length", str(len(wrapped)).encode()))
        await send({"type": "http.response.start", "status": status, "headers": clean})
        await send({"type": "http.response.body", "body": wrapped})


def _error_code_from_detail(
    detail: Any,
) -> tuple[str, str, list[dict[str, Any]] | dict[str, str] | None]:
    """Split ``HTTPException.detail`` into (code, message, fields).

    Routes raise ``HTTPException(detail={"code", "message", "fields"})`` — the
    same shape the backend uses. Passing that dict through as ``fields`` makes
    the client see ``error.message = "Request failed"`` and field errors keyed
    by ``code``/``message`` instead of the real field names.
    """
    if isinstance(detail, list):
        return "validation_error", "Request validation failed", detail
    if isinstance(detail, dict):
        code = str(detail.get("code") or "http_error")
        message = str(detail.get("message") or code)
        return code, message, detail.get("fields")
    text = str(detail) if detail is not None else "Request failed"
    return text, text, None


def install_error_handlers(app: FastAPI) -> None:
    """Errors under ``/api`` answer the same envelope as the backend."""

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError):
        fields = [
            {
                "loc": ".".join(str(part) for part in error.get("loc", ())),
                "message": error.get("msg", "Invalid value"),
            }
            for error in exc.errors()
        ]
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

    @app.exception_handler(Exception)
    async def _unhandled_error(request: Request, exc: Exception):
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        logger.exception(
            "Unhandled error on %s (request_id=%s)", request.url.path, request_id
        )
        return JSONResponse(
            status_code=500,
            content=error_envelope(
                code="internal_error", message="Internal server error"
            ),
            headers={"x-request-id": request_id},
        )
