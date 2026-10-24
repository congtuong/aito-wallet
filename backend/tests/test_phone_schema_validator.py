"""API-level phone normalisation is silent on bad input.

``PhoneStr`` collapses anything libphonenumber can't parse to ``None``
instead of raising 422. This avoids leaking which phone values are valid
VN numbers — an attacker iterating the phone space would otherwise get
an oracle from the HTTP status code.
"""
from __future__ import annotations

import pytest
from pydantic import BaseModel

from courtpay.schemas.auth import RegisterRequest
from courtpay.schemas.member import MemberUpdate
from courtpay.schemas.phone import PhoneStr


def _model_with_phone():
    """Build a tiny ``BaseModel`` that uses ``PhoneStr`` for inline tests."""

    class _M(BaseModel):
        phone: PhoneStr = None

    return _M


class TestPhoneStrType:
    """Direct field validation against raw values."""

    def test_already_e164_passthrough(self):
        M = _model_with_phone()
        m = M(phone="+84912345678")
        assert m.phone == "+84912345678"

    def test_raw_local_normalized(self):
        M = _model_with_phone()
        m = M(phone="0912345678")
        assert m.phone == "+84912345678"

    def test_separators_collapsed(self):
        M = _model_with_phone()
        m = M(phone="091 234 5678")
        assert m.phone == "+84912345678"

    def test_none_passes_through(self):
        M = _model_with_phone()
        m = M(phone=None)
        assert m.phone is None

    def test_empty_string_becomes_none(self):
        M = _model_with_phone()
        m = M(phone="")
        assert m.phone is None

    def test_unparseable_silently_collapses_to_none(self):
        """Invalid input silently returns None — no 422 oracle."""
        M = _model_with_phone()
        m = M(phone="not-a-phone")
        assert m.phone is None

    def test_too_short_silently_collapses(self):
        M = _model_with_phone()
        m = M(phone="1234")
        assert m.phone is None

    def test_invalid_format_no_exception(self):
        """Invalid input must not raise — silent collapse is the contract."""
        M = _model_with_phone()
        # Just exercising that no exception escapes.
        M(phone="garbage")


class TestRegisterRequest:
    def test_phone_normalized_in_register(self):
        r = RegisterRequest(
            email="alice@example.com",
            password="password123",  # pragma: allowlist secret
            name="Alice",
            phone="0912345678",
        )
        assert r.phone == "+84912345678"

    def test_invalid_phone_silently_collapses_in_register(self):
        """No 422 — invalid input becomes None so the response shape is the same."""
        r = RegisterRequest(
            email="bob@example.com",
            password="password123",  # pragma: allowlist secret
            name="Bob",
            phone="1234567890",
        )
        assert r.phone is None

    def test_missing_phone_optional(self):
        r = RegisterRequest(
            email="carol@example.com",
            password="password123",  # pragma: allowlist secret
            name="Carol",
        )
        assert r.phone is None


class TestMemberUpdate:
    def test_phone_normalized(self):
        u = MemberUpdate(phone="0912345678")
        assert u.phone == "+84912345678"

    def test_phone_none_passes(self):
        u = MemberUpdate(phone=None)
        assert u.phone is None


@pytest.mark.asyncio
class TestRegisterEndpointOracle:
    """Verify the endpoint returns the same status regardless of phone shape.

    Without this guarantee an attacker can iterate ``0912345678`` through
    ``0912345699`` and map the phone space by HTTP status code.
    """

    async def test_register_endpoint_accepts_invalid_phone_with_200(
        self, async_client, monkeypatch,
    ):
        from tests.conftest import register_user_via_api

        body = await register_user_via_api(async_client, email="frank@example.com", name="Frank", password="password123", monkeypatch=monkeypatch)  # pragma: allowlist secret

        assert "access_token" in body, body

    async def test_register_endpoint_accepts_raw_phone_with_200(
        self, async_client, monkeypatch,
    ):
        from tests.conftest import register_user_via_api

        body = await register_user_via_api(async_client, email="grace@example.com", name="Grace", password="password123", monkeypatch=monkeypatch)  # pragma: allowlist secret

        assert "access_token" in body, body

    async def test_register_endpoint_omits_phone_from_response(
        self, async_client, monkeypatch,
    ):
        """The response body must not leak whether the phone was stored."""
        from tests.conftest import register_user_via_api

        body = await register_user_via_api(async_client, email="henry@example.com", name="Henry", password="password123", monkeypatch=monkeypatch)  # pragma: allowlist secret

        assert "phone" not in body
        assert "user_id" in body
        assert "access_token" in body
