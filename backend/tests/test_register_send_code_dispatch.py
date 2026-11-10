"""What ``register/send-code`` actually did.

The route used to answer ``{"email_sent": true}`` unconditionally. For an
address that already has a verified account the service returned early —
no code, no ARQ job, no email — so the user waited on a code that could
never arrive and the worker stayed idle. These tests pin the honest
contract:

- a fresh address queues the email (``sent``),
- a verified account is reported as ``already_registered`` (409),
- a broker that refuses the job is reported as ``queue_unavailable`` (503),
- a resend with nothing pending is ``nothing_to_send`` (409).
"""

from __future__ import annotations

from datetime import UTC

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.user import User
from courtpay.services.auth.dispatch import CodeDispatchStatus
from courtpay.services.auth.verification_service import VerificationService


@pytest.fixture(autouse=True)
def _silence_queue(monkeypatch):
    """Every test decides what the broker does; none of them touch Redis."""
    from courtpay.services.auth import verification_codes

    async def _never_enqueue(*_args, **_kwargs):  # pragma: no cover - override below
        raise AssertionError("_send_email must be stubbed by the test")

    monkeypatch.setattr(
        verification_codes.VerificationCodesMixin, "_send_email", _never_enqueue
    )


def _stub_send(monkeypatch, *, queued: bool):
    from courtpay.services.auth import verification_codes

    async def _send(self, *, to_email, name, code):
        return queued

    monkeypatch.setattr(verification_codes.VerificationCodesMixin, "_send_email", _send)


async def _seed(db: AsyncSession, email: str, *, verified: bool) -> User:
    user = User(
        email=email,
        name="Seed",
        password_hash="x",
        webhook_secret="secret",
        email_verified_at=None,
    )
    db.add(user)
    await db.flush()
    if verified:
        from datetime import datetime

        user.email_verified_at = datetime.now(UTC)
        await db.flush()
    return user


@pytest.mark.asyncio
async def test_send_code_reports_sent_for_a_fresh_address(
    db_session: AsyncSession, monkeypatch
):
    _stub_send(monkeypatch, queued=True)
    svc = VerificationService(db_session)

    status = await svc.send_code(
        email="fresh-dispatch@example.com",
        name="Fresh",
        password="goodpass123",  # pragma: allowlist secret
    )

    assert status is CodeDispatchStatus.SENT


@pytest.mark.asyncio
async def test_send_code_reports_already_registered_for_a_verified_account(
    db_session: AsyncSession, monkeypatch
):
    _stub_send(monkeypatch, queued=True)
    await _seed(db_session, "verified-dispatch@example.com", verified=True)
    svc = VerificationService(db_session)

    status = await svc.send_code(
        email="verified-dispatch@example.com",
        name="Verified",
        password="goodpass123",  # pragma: allowlist secret
    )

    assert status is CodeDispatchStatus.ALREADY_REGISTERED


@pytest.mark.asyncio
async def test_send_code_reports_queue_unavailable_when_the_broker_refuses(
    db_session: AsyncSession, monkeypatch
):
    _stub_send(monkeypatch, queued=False)
    svc = VerificationService(db_session)

    status = await svc.send_code(
        email="no-broker@example.com",
        name="NoBroker",
        password="goodpass123",  # pragma: allowlist secret
    )

    assert status is CodeDispatchStatus.QUEUE_UNAVAILABLE


@pytest.mark.asyncio
async def test_resend_reports_nothing_to_send_without_a_pending_code(
    db_session: AsyncSession, monkeypatch
):
    _stub_send(monkeypatch, queued=True)
    svc = VerificationService(db_session)

    status = await svc.resend_code(email="cold-resend@example.com")

    assert status is CodeDispatchStatus.NOTHING_TO_SEND


@pytest.mark.asyncio
async def test_send_code_matches_an_existing_address_regardless_of_case(
    db_session: AsyncSession, monkeypatch
):
    """``TuongBCK@Gmail.com`` is the same account as ``tuongbck@gmail.com``."""
    _stub_send(monkeypatch, queued=True)
    await _seed(db_session, "tuongbck@gmail.com", verified=True)
    svc = VerificationService(db_session)

    status = await svc.send_code(
        email="TuongBCK@Gmail.com",
        name="Tuong",
        password="goodpass123",  # pragma: allowlist secret
    )

    assert status is CodeDispatchStatus.ALREADY_REGISTERED
    from sqlalchemy import func, select

    total = await db_session.scalar(
        select(func.count())
        .select_from(User)
        .where(func.lower(User.email) == "tuongbck@gmail.com")
    )
    assert total == 1, "a differently-cased address must not create a second user"


@pytest.mark.asyncio
async def test_send_code_stores_the_address_in_canonical_form(
    db_session: AsyncSession, monkeypatch
):
    _stub_send(monkeypatch, queued=True)
    svc = VerificationService(db_session)

    status = await svc.send_code(
        email="  Mixed.Case@Example.COM  ",
        name="Mixed",
        password="goodpass123",  # pragma: allowlist secret
    )

    from sqlalchemy import select

    stored = await db_session.scalar(
        select(User.email).where(User.email == "mixed.case@example.com")
    )
    assert status is CodeDispatchStatus.SENT
    assert stored == "mixed.case@example.com"


# ---------------------------------------------------------------------------
# HTTP contract
# ---------------------------------------------------------------------------


async def _post_send_code(db_session: AsyncSession, email: str):
    from courtpay.database import get_db
    from courtpay.main import app
    from courtpay.middleware.register_rate_limit import limiter

    limiter.reset()
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            return await client.post(
                "/api/auth/register/send-code",
                json={"email": email, "name": "Dispatch"},
            )
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_send_code_http_reports_202_only_when_the_mail_was_queued(
    db_session: AsyncSession, monkeypatch
):
    _stub_send(monkeypatch, queued=True)

    response = await _post_send_code(db_session, "http-fresh@example.com")

    assert response.status_code == 202, response.text
    assert response.json() == {"email_sent": True}


@pytest.mark.asyncio
async def test_send_code_http_tells_the_caller_the_account_exists(
    db_session: AsyncSession, monkeypatch
):
    _stub_send(monkeypatch, queued=True)
    await _seed(db_session, "http-verified@example.com", verified=True)

    response = await _post_send_code(db_session, "http-verified@example.com")

    assert response.status_code == 409, response.text
    assert response.json()["detail"] == "email_taken"


@pytest.mark.asyncio
async def test_send_code_http_reports_a_broker_failure_as_503(
    db_session: AsyncSession, monkeypatch
):
    _stub_send(monkeypatch, queued=False)

    response = await _post_send_code(db_session, "http-no-broker@example.com")

    assert response.status_code == 503, response.text
    assert response.json()["detail"] == "email_dispatch_failed"
