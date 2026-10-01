"""API-level phone validation surfaces a 422 for bad input.

The ``PhoneStr`` BeforeValidator runs at the Pydantic request body, normalising
free-form input to canonical E.164 and rejecting anything the libphonenumber
parser can't read. Behaviour locked here so silent-shape drift doesn't reach
the database layer.
"""
from __future__ import annotations

import pytest
from pydantic import BaseModel, ValidationError

from app.schemas.auth import RegisterRequest
from app.schemas.member import MemberCreate, MemberUpdate
from app.schemas.phone import PhoneStr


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

    def test_unparseable_raises_422(self):
        M = _model_with_phone()
        with pytest.raises(ValidationError) as exc:
            M(phone="not-a-phone")
        assert "Invalid phone number" in str(exc.value)

    def test_too_short_raises_422(self):
        M = _model_with_phone()
        with pytest.raises(ValidationError) as exc:
            M(phone="1234")
        assert "Invalid phone number" in str(exc.value)


class TestRegisterRequest:
    def test_phone_normalized_in_register(self):
        r = RegisterRequest(
            email="alice@example.com",
            password="password123",
            name="Alice",
            phone="0912345678",
        )
        assert r.phone == "+84912345678"

    def test_invalid_phone_rejected(self):
        with pytest.raises(ValidationError):
            RegisterRequest(
                email="bob@example.com",
                password="password123",
                name="Bob",
                phone="1234567890",
            )

    def test_missing_phone_optional(self):
        r = RegisterRequest(
            email="carol@example.com",
            password="password123",
            name="Carol",
        )
        assert r.phone is None


class TestMemberCreate:
    def test_phone_normalized(self):
        m = MemberCreate(name="Dave", phone="0987654321")
        assert m.phone == "+84987654321"

    def test_invalid_phone_rejected(self):
        with pytest.raises(ValidationError):
            MemberCreate(name="Eve", phone="garbage")


class TestMemberUpdate:
    def test_phone_normalized(self):
        u = MemberUpdate(phone="0912345678")
        assert u.phone == "+84912345678"

    def test_phone_none_passes(self):
        u = MemberUpdate(phone=None)
        assert u.phone is None


@pytest.mark.asyncio
class TestRegisterEndpointRejects:
    async def test_register_endpoint_rejects_invalid_phone_with_422(
        self, async_client
    ):
        r = await async_client.post(
            "/api/auth/register",
            json={
                "email": "frank@example.com",
                "password": "password123",
                "name": "Frank",
                "phone": "1234567890",
            },
        )
        assert r.status_code == 422
        body = r.json()
        joined = str(body)
        assert "phone" in joined
        assert "Invalid phone number" in joined

    async def test_register_endpoint_accepts_raw_phone(
        self, async_client
    ):
        r = await async_client.post(
            "/api/auth/register",
            json={
                "email": "grace@example.com",
                "password": "password123",
                "name": "Grace",
                "phone": "0912345678",
            },
        )
        assert r.status_code == 200, r.text