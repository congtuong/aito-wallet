import json
from unittest.mock import patch

import pytest

from app.tools import payment_tools


@pytest.mark.asyncio
async def test_generate_bank_transfer_qr_returns_structured():
    backend_response = {
        "transfer_id": "transfer-1",
        "amount": 100000,
        "qr_payload": "000201010212",
        "status": "pending",
        "description": "Settlement",
        "transfer_content": "BMTRANSFER1",
        "bank_bin": "970422",
        "bank_account_number": "123456",
        "bank_account_name": "RECEIVER",
    }

    with patch("app.tools.payment_tools._request_backend", return_value=backend_response) as mock_request:
        result = await payment_tools.generate_bank_transfer_qr(
            tenant_id="tenant-1",
            auth_token="token-1",
            transfer_id="transfer-1",
        )

    assert result["success"] is True
    assert result["data"]["transfer_id"] == "transfer-1"
    assert result["data"]["qr_payload"] == "000201010212"
    mock_request.assert_awaited_once_with(
        "POST",
        "/api/tenants/tenant-1/payments/bank-transfer-requests",
        "token-1",
        {"transfer_id": "transfer-1"},
    )


@pytest.mark.asyncio
async def test_generate_bank_transfer_qr_returns_fail_on_error():
    with patch("app.tools.payment_tools._request_backend", return_value={"success": False, "message": "No bank config"}):
        result = await payment_tools.generate_bank_transfer_qr(
            tenant_id="tenant-1",
            auth_token="token-1",
            transfer_id="transfer-1",
        )

    assert result["success"] is False
    assert "No bank config" in result["message"]


@pytest.mark.asyncio
async def test_request_payment_review_returns_structured():
    backend_response = {"id": "payment-1", "status": "progressing", "amount": 50000}

    with patch("app.tools.payment_tools._request_backend", return_value=backend_response) as mock_request:
        result = await payment_tools.request_payment_review("tenant-1", "token-1", "payment-1")

    assert result["success"] is True
    assert result["data"]["status"] == "progressing"
    mock_request.assert_awaited_once_with(
        "POST",
        "/api/tenants/tenant-1/payments/payment-1/request-review",
        "token-1",
    )


@pytest.mark.asyncio
async def test_approve_payment_review_returns_structured():
    backend_response = {"id": "payment-1", "status": "completed", "amount": 50000}

    with patch("app.tools.payment_tools._request_backend", return_value=backend_response) as mock_request:
        result = await payment_tools.approve_payment_review("tenant-1", "token-1", "payment-1")

    assert result["success"] is True
    assert result["data"]["status"] == "completed"
    mock_request.assert_awaited_once_with(
        "POST",
        "/api/tenants/tenant-1/payments/payment-1/approve",
        "token-1",
    )


@pytest.mark.asyncio
async def test_reject_payment_review_returns_structured():
    backend_response = {"id": "payment-1", "status": "rejected", "amount": 50000}

    with patch("app.tools.payment_tools._request_backend", return_value=backend_response) as mock_request:
        result = await payment_tools.reject_payment_review("tenant-1", "token-1", "payment-1")

    assert result["success"] is True
    assert result["data"]["status"] == "rejected"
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


def test_extract_error_detail_parses_json():
    detail = payment_tools._extract_error_detail('{"detail": "No bank config found"}')
    assert detail == "No bank config found"


def test_extract_error_detail_falls_back_to_raw():
    detail = payment_tools._extract_error_detail("plain error text")
    assert detail == "plain error text"
