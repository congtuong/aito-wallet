import json
from unittest.mock import patch

import pytest

from app.tools import payment_tools


@pytest.mark.asyncio
async def test_generate_bank_transfer_qr_calls_backend_endpoint():
    expected = {
        "transfer_id": "transfer-1",
        "qr_payload": "000201010212",
        "status": "pending",
    }

    with patch("app.tools.payment_tools._request_backend_json", return_value=expected) as mock_request:
        result = await payment_tools.generate_bank_transfer_qr(
            tenant_id="tenant-1",
            auth_token="token-1",
            transfer_id="transfer-1",
            bank_config_id="bank-1",
        )

    assert result == expected
    mock_request.assert_awaited_once_with(
        "POST",
        "/api/tenants/tenant-1/payments/bank-transfer-requests",
        "token-1",
        {"transfer_id": "transfer-1", "bank_config_id": "bank-1"},
    )


@pytest.mark.asyncio
async def test_request_payment_review_calls_backend_endpoint():
    expected = {"id": "payment-1", "status": "progressing"}

    with patch("app.tools.payment_tools._request_backend_json", return_value=expected) as mock_request:
        result = await payment_tools.request_payment_review("tenant-1", "token-1", "payment-1")

    assert result == expected
    mock_request.assert_awaited_once_with(
        "POST",
        "/api/tenants/tenant-1/payments/payment-1/request-review",
        "token-1",
    )


@pytest.mark.asyncio
async def test_approve_payment_review_calls_backend_endpoint():
    expected = {"id": "payment-1", "status": "completed"}

    with patch("app.tools.payment_tools._request_backend_json", return_value=expected) as mock_request:
        result = await payment_tools.approve_payment_review("tenant-1", "token-1", "payment-1")

    assert result == expected
    mock_request.assert_awaited_once_with(
        "POST",
        "/api/tenants/tenant-1/payments/payment-1/approve",
        "token-1",
    )


@pytest.mark.asyncio
async def test_reject_payment_review_calls_backend_endpoint():
    expected = {"id": "payment-1", "status": "rejected"}

    with patch("app.tools.payment_tools._request_backend_json", return_value=expected) as mock_request:
        result = await payment_tools.reject_payment_review("tenant-1", "token-1", "payment-1")

    assert result == expected
    mock_request.assert_awaited_once_with(
        "POST",
        "/api/tenants/tenant-1/payments/payment-1/reject",
        "token-1",
    )


def test_build_backend_request_includes_bearer_token_and_json_payload():
    request = payment_tools._build_backend_request(
        "POST",
        "/api/tenants/tenant-1/payments/bank-transfer-requests",
        "token-1",
        {"transfer_id": "transfer-1"},
    )

    assert request.get_full_url().endswith("/api/tenants/tenant-1/payments/bank-transfer-requests")
    assert request.get_method() == "POST"
    assert request.headers["Authorization"] == "Bearer token-1"
    assert json.loads(request.data.decode("utf-8")) == {"transfer_id": "transfer-1"}
