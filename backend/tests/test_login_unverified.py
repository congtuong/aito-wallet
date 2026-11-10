"""Login must send an unverified account to the verification step.

A two-step registration writes the user row *before* the code is
confirmed, and that row deliberately has no usable password yet. Logging
in at that point used to answer a flat 401 "Invalid email or password" —
wrong (the password may be right) and a dead end (nothing told the user
what to do). The contract pinned here:

- an unverified account is a 403 ``email_not_verified`` the client can
  route on,
- a verified account with a wrong password stays a plain 401,
- the pending row carries no placeholder password, and a resend never
  overwrites an existing hash,
- verifying requires a password while the row has none, so an account
  can never end up unloggable.
"""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.auth.password import hash_password, verify_password
from courtpay.models.user import User
from courtpay.services.auth.errors import (
    EmailNotVerifiedError,
    PasswordNotSetError,
)
from courtpay.services.auth.verification_service import VerificationService


async def _seed(
    db: AsyncSession,
    email: str,
    *,
    verified: bool,
    password: str | None,
) -> User:
    from datetime import UTC, datetime

    user = User(
        email=email,
        name="Seed",
        password_hash=hash_password(password) if password else None,
        webhook_secret="secret",  # pragma: allowlist secret
        email_verified_at=datetime.now(UTC) if verified else None,
    )
    db.add(user)
    await db.flush()
    return user


async def _login(svc_email: str, password: str, db: AsyncSession):
    from courtpay.services.auth.service import AuthService
    from courtpay.shared.repository import SQLAlchemyRepository

    service = AuthService(SQLAlchemyRepository(User, db), db)
    return await service.login(svc_email, password)


@pytest.mark.asyncio
async def test_login_refuses_a_pending_registration(db_session: AsyncSession):
    """No password is set until the code is confirmed → not a 401."""
    await _seed(db_session, "pending-login@example.com", verified=False, password=None)

    with pytest.raises(EmailNotVerifiedError):
        await _login("pending-login@example.com", "whatever123", db_session)


@pytest.mark.asyncio
async def test_login_refuses_an_unverified_account_even_with_the_right_password(
    db_session: AsyncSession,
):
    await _seed(
        db_session,
        "unverified-login@example.com",
        verified=False,
        password="rightpass123",  # pragma: allowlist secret
    )

    with pytest.raises(EmailNotVerifiedError):
        await _login("unverified-login@example.com", "rightpass123", db_session)


@pytest.mark.asyncio
async def test_login_refuses_a_passwordless_confirmed_account_with_its_own_code(
    db_session: AsyncSession,
):
    """A Google-created account: verified address, no password.

    Its address is already confirmed, so "verify your email" is wrong and a
    dead end — it must answer ``password_not_set`` instead.
    """
    await _seed(db_session, "oauth-only@example.com", verified=True, password=None)

    with pytest.raises(PasswordNotSetError):
        await _login("oauth-only@example.com", "anything123", db_session)


@pytest.mark.asyncio
async def test_login_keeps_401_for_a_wrong_password_on_a_verified_account(
    db_session: AsyncSession,
):
    await _seed(
        db_session,
        "verified-login@example.com",
        verified=True,
        password="rightpass123",  # pragma: allowlist secret
    )

    with pytest.raises(ValueError, match="Invalid credentials"):
        await _login("verified-login@example.com", "wrongpass123", db_session)


@pytest.mark.asyncio
async def test_login_accepts_any_case_of_the_address(db_session: AsyncSession):
    await _seed(
        db_session,
        "case.login@example.com",
        verified=True,
        password="rightpass123",  # pragma: allowlist secret
    )

    tokens = await _login("Case.Login@Example.COM", "rightpass123", db_session)

    assert tokens["access_token"]


@pytest.mark.asyncio
async def test_send_code_leaves_the_password_unset(
    db_session: AsyncSession, monkeypatch
):
    from courtpay.services.auth import verification_codes

    async def _queued(self, *, to_email, name, code):
        return True

    monkeypatch.setattr(
        verification_codes.VerificationCodesMixin, "_send_email", _queued
    )

    await VerificationService(db_session).send_code(
        email="no-placeholder@example.com",
        name="NoPlaceholder",
        password="realpass123",  # pragma: allowlist secret
    )
    from sqlalchemy import select

    user = await db_session.scalar(
        select(User).where(User.email == "no-placeholder@example.com")
    )
    assert user is not None
    assert user.password_hash is None


@pytest.mark.asyncio
async def test_resend_never_wipes_an_existing_password_hash(
    db_session: AsyncSession, monkeypatch
):
    from courtpay.services.auth import verification_codes

    async def _queued(self, *, to_email, name, code):
        return True

    monkeypatch.setattr(
        verification_codes.VerificationCodesMixin, "_send_email", _queued
    )
    user = await _seed(
        db_session,
        "resend-hash@example.com",
        verified=False,
        password="rightpass123",  # pragma: allowlist secret
    )
    original = user.password_hash

    await VerificationService(db_session).resend_code(email="resend-hash@example.com")

    from sqlalchemy import select

    stored = await db_session.scalar(
        select(User.password_hash).where(User.id == user.id)
    )
    assert stored == original
    assert verify_password("rightpass123", stored)


@pytest.mark.asyncio
async def test_verify_requires_a_password_when_the_row_has_none(
    db_session: AsyncSession, monkeypatch
):
    from courtpay.services.auth import verification_codes

    code_holder: dict[str, str] = {}

    async def _queued(self, *, to_email, name, code):
        code_holder["code"] = code
        return True

    monkeypatch.setattr(
        verification_codes.VerificationCodesMixin, "_send_email", _queued
    )
    service = VerificationService(db_session)
    await service.send_code(
        email="verify-needs-password@example.com",
        name="NeedsPassword",
        password="placeholder-is-not-stored",  # pragma: allowlist secret
    )

    from fastapi import HTTPException

    from courtpay.routers.registration import _apply_register_profile
    from courtpay.schemas.auth import VerifyCodeRequest

    user, _joined = await service.verify_code(
        email="verify-needs-password@example.com",
        code=code_holder["code"],
    )
    with pytest.raises(HTTPException) as excinfo:
        await _apply_register_profile(
            db_session,
            user,
            VerifyCodeRequest(
                email="verify-needs-password@example.com",
                code=code_holder["code"],
                password="",
                confirm_password="",
                name="",
            ),
        )

    assert excinfo.value.status_code == 400
    assert excinfo.value.detail == "password_required"


@pytest.mark.asyncio
async def test_verify_with_a_password_then_login_works(
    db_session: AsyncSession, monkeypatch
):
    from courtpay.services.auth import verification_codes

    code_holder: dict[str, str] = {}

    async def _queued(self, *, to_email, name, code):
        code_holder["code"] = code
        return True

    monkeypatch.setattr(
        verification_codes.VerificationCodesMixin, "_send_email", _queued
    )
    service = VerificationService(db_session)
    await service.send_code(
        email="verify-then-login@example.com",
        name="VerifyThenLogin",
        password="pending",  # pragma: allowlist secret
    )
    user, _joined = await service.verify_code(
        email="verify-then-login@example.com",
        code=code_holder["code"],
    )

    from courtpay.routers.registration import _apply_register_profile
    from courtpay.schemas.auth import VerifyCodeRequest

    await _apply_register_profile(
        db_session,
        user,
        VerifyCodeRequest(
            email="verify-then-login@example.com",
            code=code_holder["code"],
            password="realpass123",  # pragma: allowlist secret
            confirm_password="realpass123",  # pragma: allowlist secret
            name="",
        ),
    )
    await db_session.commit()

    from sqlalchemy import select

    row = (
        await db_session.execute(
            select(User.password_hash, User.email_verified_at).where(
                User.email == "verify-then-login@example.com"
            )
        )
    ).one()
    assert row.email_verified_at is not None
    assert row.password_hash is not None

    tokens = await _login("verify-then-login@example.com", "realpass123", db_session)
    assert tokens["access_token"]


@pytest.mark.asyncio
async def test_login_endpoint_answers_403_email_not_verified(
    db_session: AsyncSession,
):
    from courtpay.database import get_db
    from courtpay.main import app

    await _seed(
        db_session,
        "http-unverified@example.com",
        verified=False,
        password="rightpass123",  # pragma: allowlist secret
    )

    app.dependency_overrides[get_db] = lambda: db_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/auth/login",
                json={
                    "email": "http-unverified@example.com",
                    "password": "rightpass123",  # pragma: allowlist secret
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "email_not_verified"


@pytest.mark.asyncio
async def test_login_endpoint_answers_403_password_not_set(
    db_session: AsyncSession,
):
    from courtpay.database import get_db
    from courtpay.main import app

    await _seed(
        db_session,
        "http-oauth-only@example.com",
        verified=True,
        password=None,
    )

    app.dependency_overrides[get_db] = lambda: db_session
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/auth/login",
                json={
                    "email": "http-oauth-only@example.com",
                    "password": "anything123",  # pragma: allowlist secret
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "password_not_set"
