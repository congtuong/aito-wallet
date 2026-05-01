"""MCP tools that proxy backend payment workflows requiring auth context."""

import asyncio
import json
import logging
import urllib.error
import urllib.request

from app.config import settings
from app.tools._response import ok, fail

logger = logging.getLogger(__name__)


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


def _extract_error_detail(body: str) -> str:
    """Extract human-readable error detail from backend JSON response."""
    try:
        data = json.loads(body)
        return data.get("detail", body)
    except (json.JSONDecodeError, TypeError):
        return body


def _read_json_response(request: urllib.request.Request) -> dict:
    try:
        with urllib.request.urlopen(request) as response:
            content = response.read().decode("utf-8")
            return json.loads(content) if content else {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8") or exc.reason
        detail = _extract_error_detail(body)
        return fail(detail)
    except urllib.error.URLError as exc:
        return fail(f"Backend request failed: {exc.reason}")


async def _request_backend(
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
) -> dict:
    payload = {"transfer_id": transfer_id}

    result = await _request_backend(
        "POST",
        f"/api/tenants/{tenant_id}/payments/bank-transfer-requests",
        auth_token,
        payload,
    )

    if result.get("success") is False:
        return result

    return ok(
        "Bank transfer QR generated",
        {
            "transfer_id": result.get("transfer_id"),
            "amount": result.get("amount"),
            "description": result.get("description"),
            "transfer_content": result.get("transfer_content"),
            "status": result.get("status"),
            "bank_bin": result.get("bank_bin"),
            "bank_account_number": result.get("bank_account_number"),
            "bank_account_name": result.get("bank_account_name"),
            "qr_payload": result.get("qr_payload"),
        },
    )


async def request_payment_review(tenant_id: str, auth_token: str, payment_id: str) -> dict:
    result = await _request_backend(
        "POST",
        f"/api/tenants/{tenant_id}/payments/{payment_id}/request-review",
        auth_token,
    )

    if result.get("success") is False:
        return result

    return ok(
        "Payment review requested",
        {
            "id": result.get("id"),
            "status": result.get("status"),
            "amount": result.get("amount"),
        },
    )


async def approve_payment_review(tenant_id: str, auth_token: str, payment_id: str) -> dict:
    result = await _request_backend(
        "POST",
        f"/api/tenants/{tenant_id}/payments/{payment_id}/approve",
        auth_token,
    )

    if result.get("success") is False:
        return result

    return ok(
        "Payment approved",
        {
            "id": result.get("id"),
            "status": result.get("status"),
            "amount": result.get("amount"),
        },
    )


async def reject_payment_review(tenant_id: str, auth_token: str, payment_id: str) -> dict:
    result = await _request_backend(
        "POST",
        f"/api/tenants/{tenant_id}/payments/{payment_id}/reject",
        auth_token,
    )

    if result.get("success") is False:
        return result

    return ok(
        "Payment rejected",
        {
            "id": result.get("id"),
            "status": result.get("status"),
            "amount": result.get("amount"),
        },
    )
