"""HTTP client for the backend API.

The MCP server is an adapter: every domain decision, database write and
authorization check lives in the backend. This module is the single place
that knows the backend URL, the service credential, the actor headers and
the backend response envelope.

Backend service auth (``courtpay.shared.service_auth``) expects::

    X-Service-Key: <SERVICE_API_KEY>
    X-Tenant-Id:   <tenant uuid>
    X-Member-Id:   <acting member uuid>

Successful JSON responses under ``/api`` wear ``{"ok": true, "data": ...}``;
failures wear ``{"ok": false, "error": {...}}``. ``request`` returns the
unwrapped ``data`` and raises ``BackendError`` (a ``ValueError`` so the MCP
tool failure-envelope decorator turns it into a model-readable failure)
for any non-2xx answer or transport error.
"""

from __future__ import annotations

from typing import Any

import httpx

from courtpay_mcp.config import settings
from courtpay_mcp.tenant_context import member_id_var, tenant_id_var

_TIMEOUT_SECONDS = 60.0
_client: httpx.AsyncClient | None = None


class BackendError(ValueError):
    """A backend failure translated into a model-readable error."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 0,
        code: str | None = None,
        fields: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.fields = fields or []

    def __str__(self) -> str:
        return self.message


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            base_url=settings.BACKEND_URL.rstrip("/"),
            timeout=_TIMEOUT_SECONDS,
        )
    return _client


async def close() -> None:
    """Close the process-wide client (tests and shutdown)."""
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


def _service_key() -> str:
    key = settings.SERVICE_API_KEY
    if not key:
        raise BackendError(
            "Backend service authentication is not configured.",
            code="service_unavailable",
        )
    return key


def _unwrap(response: httpx.Response) -> Any:
    if response.status_code == 204 or not response.content:
        return None
    try:
        payload = response.json()
    except ValueError:
        payload = None

    if isinstance(payload, dict):
        if payload.get("ok") is True and "data" in payload:
            return payload["data"]
        if payload.get("ok") is False:
            error = payload.get("error") or {}
            message = (
                error.get("message")
                if isinstance(error, dict)
                else str(error)
            ) or "Backend request failed"
            raise BackendError(
                str(message),
                status_code=response.status_code,
                code=(error.get("code") if isinstance(error, dict) else None),
                fields=(error.get("fields") if isinstance(error, dict) else None),
            )
        if response.status_code >= 400:
            detail = payload.get("detail") or payload.get("message")
            if isinstance(detail, dict):
                message = detail.get("message") or detail.get("code") or str(detail)
            elif detail:
                message = str(detail)
            else:
                message = str(payload)
            raise BackendError(message, status_code=response.status_code)
    if response.status_code >= 400:
        raise BackendError(
            response.text or f"Backend request failed ({response.status_code})",
            status_code=response.status_code,
        )
    return payload


async def request(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json: Any = None,
    tenant_id: str | None = None,
    member_id: str | None = None,
) -> Any:
    """Call the backend as the internal service and return unwrapped data."""
    actor_tenant = tenant_id or tenant_id_var.get()
    actor_member = member_id or member_id_var.get()
    headers = {"X-Service-Key": _service_key()}
    if actor_tenant:
        headers["X-Tenant-Id"] = actor_tenant
    if actor_member:
        headers["X-Member-Id"] = actor_member

    clean_params = (
        {k: v for k, v in params.items() if v is not None}
        if params is not None
        else None
    )
    try:
        response = await _get_client().request(
            method,
            path,
            params=clean_params,
            json=json,
            headers=headers,
        )
    except httpx.HTTPError as exc:
        raise BackendError(
            f"Backend service unavailable: {exc}",
            code="backend_unavailable",
        ) from exc
    return _unwrap(response)


async def paginate(
    path: str,
    *,
    params: dict[str, Any] | None = None,
    tenant_id: str | None = None,
    member_id: str | None = None,
    page_size: int = 100,
) -> list[Any]:
    """Collect every item of a backend paginated endpoint."""
    items: list[Any] = []
    page = 1
    while True:
        query = dict(params or {})
        query["page"] = page
        query["page_size"] = page_size
        payload = await request(
            "GET",
            path,
            params=query,
            tenant_id=tenant_id,
            member_id=member_id,
        )
        if isinstance(payload, dict) and isinstance(payload.get("items"), list):
            batch = payload["items"]
            pages = payload.get("pages")
            total = payload.get("total")
        elif isinstance(payload, list):
            batch = payload
            pages = None
            total = None
        else:
            return items
        items.extend(batch)
        if not batch:
            break
        if pages is not None:
            if page >= int(pages):
                break
        elif total is not None:
            if len(items) >= int(total):
                break
        elif len(batch) < page_size:
            break
        page += 1
    return items
