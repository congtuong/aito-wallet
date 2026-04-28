"""MCP tools that proxy backend payment workflows requiring auth context."""

import asyncio
import json
import urllib.error
import urllib.request

from app.config import settings


def _build_backend_request(
    method: str,
    path: str,
    auth_token: str,
    body: dict | None = None,
) -> urllib.request.Request:
    payload = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        url=f"{settings.BACKEND_URL}{path}",
        data=payload,
        method=method,
    )
    request.add_header("Authorization", f"Bearer {auth_token}")
    request.add_header("Content-Type", "application/json")
    return request


def _read_json_response(request: urllib.request.Request) -> dict:
    try:
        with urllib.request.urlopen(request) as response:
            content = response.read().decode("utf-8")
            return json.loads(content) if content else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8") or exc.reason
        raise ValueError(detail) from exc
    except urllib.error.URLError as exc:
        raise ValueError(f"Backend request failed: {exc.reason}") from exc


async def _request_backend_json(
    method: str,
    path: str,
    auth_token: str,
    body: dict | None = None,
) -> dict:
    request = _build_backend_request(method, path, auth_token, body)
    return await asyncio.to_thread(_read_json_response, request)


async def generate_bank_transfer_qr(
    tenant_id: str,
    auth_token: str,
    transfer_id: str,
    bank_config_id: str | None = None,
) -> dict:
    payload = {"transfer_id": transfer_id}
    if bank_config_id:
        payload["bank_config_id"] = bank_config_id
    return await _request_backend_json(
        "POST",
        f"/api/tenants/{tenant_id}/payments/bank-transfer-requests",
        auth_token,
        payload,
    )


async def request_payment_review(tenant_id: str, auth_token: str, payment_id: str) -> dict:
    return await _request_backend_json(
        "POST",
        f"/api/tenants/{tenant_id}/payments/{payment_id}/request-review",
        auth_token,
    )


async def approve_payment_review(tenant_id: str, auth_token: str, payment_id: str) -> dict:
    return await _request_backend_json(
        "POST",
        f"/api/tenants/{tenant_id}/payments/{payment_id}/approve",
        auth_token,
    )


async def reject_payment_review(tenant_id: str, auth_token: str, payment_id: str) -> dict:
    return await _request_backend_json(
        "POST",
        f"/api/tenants/{tenant_id}/payments/{payment_id}/reject",
        auth_token,
    )
