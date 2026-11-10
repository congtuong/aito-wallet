"""One address, whatever case it is typed in.

Email identifiers are stored canonical (trimmed, lower-cased) and every
comparison is case-insensitive. These tests cover the paths that still
compared raw strings: the verification claim, the password-reset lookup,
the register duplicate check, the mail recipient, and the rate-limit
bucket (where a case variant used to buy a fresh allowance).
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.password import hash_password
from courtpay.models.user import User


@pytest.fixture(autouse=True)
def _queue(monkeypatch):
    """Capture what the service asks the broker to send."""
    from courtpay.services.auth import verification_codes

    sent: list[str] = []

    async def _send(self, *, to_email, name, code):
        sent.append(to_email)
        return True

    monkeypatch.setattr(verification_codes.VerificationCodesMixin, "_send_email", _send)
    yield sent


async def _verified_user(db: AsyncSession, email: str) -> User:
    user = User(
        email=email,
        name="Case",
        password_hash=hash_password("rightpass123"),
        webhook_secret="secret",
        email_verified_at=datetime.now(UTC),
    )
    db.add(user)
    await db.flush()
    return user


@pytest.mark.asyncio
async def test_send_code_targets_the_canonical_address(
    db_session: AsyncSession, _queue
):
    from courtpay.services.auth.verification_service import VerificationService

    await VerificationService(db_session).send_code(
        email="Mixed.Case@Example.COM",
        name="Mixed",
        password=None,
    )

    assert _queue == ["mixed.case@example.com"]


@pytest.mark.asyncio
async def test_verify_accepts_a_differently_cased_email(db_session: AsyncSession):
    from courtpay.services.auth.verification_service import VerificationService

    service = VerificationService(db_session)
    captured: dict[str, str] = {}

    async def _send(self, *, to_email, name, code):
        captured["code"] = code
        return True

    import courtpay.services.auth.verification_codes as codes

    original = codes.VerificationCodesMixin._send_email
    codes.VerificationCodesMixin._send_email = _send
    try:
        await service.send_code(
            email="claim.case@example.com", name="Claim", password=None
        )
    finally:
        codes.VerificationCodesMixin._send_email = original

    user, _joined = await service.verify_code(
        email="Claim.CASE@Example.com",
        code=captured["code"],
    )

    assert user.email == "claim.case@example.com"
    assert user.email_verified_at is not None


@pytest.mark.asyncio
async def test_password_reset_lookup_is_case_insensitive(db_session: AsyncSession):
    from courtpay.services.auth.service import AuthService
    from courtpay.shared.repository import SQLAlchemyRepository

    await _verified_user(db_session, "reset.case@example.com")
    service = AuthService(SQLAlchemyRepository(User, db_session), db_session)

    dispatch = await service.request_password_reset("Reset.Case@Example.COM")

    assert dispatch is not None
    assert dispatch.email == "reset.case@example.com"


@pytest.mark.asyncio
async def test_register_rejects_a_case_variant_of_an_existing_address(
    db_session: AsyncSession,
):
    from courtpay.services.auth.service import AuthService
    from courtpay.shared.repository import SQLAlchemyRepository

    await _verified_user(db_session, "dup.case@example.com")
    service = AuthService(SQLAlchemyRepository(User, db_session), db_session)

    with pytest.raises(ValueError, match="already registered"):
        await service.register(
            email="DUP.Case@Example.COM",
            password="rightpass123",
            name="Dup",
        )


def test_rate_limit_bucket_ignores_the_address_case():
    from courtpay.middleware.register_rate_limit import (
        SEND_LIMIT,
        check_send_code,
        limiter,
    )

    limiter.reset()
    for _ in range(SEND_LIMIT):
        assert check_send_code("Bucket@Example.com") is True

    # The same address typed differently is the same bucket — no fresh
    # allowance, otherwise a spammer changes case to bypass the limit.
    assert check_send_code("bucket@example.com") is False
