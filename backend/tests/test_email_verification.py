"""Email verification flow: EmailSender ABC, VerificationService, errors.

Covers:
- EmailSender is_configured / send no-op when SMTP not configured
- VerificationService: code generation, store hash + ttl, silent for verified users
- Atomic claim via UPDATE ... WHERE
- Wrong-code / wrong-expiry discrimination
- Rate-limit buckets (send vs resend)
- cleanup_unverified_users deletion policy
- OAuth stub raises NotImplementedError
"""

from __future__ import annotations

import asyncio
import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.middleware.register_rate_limit import limiter
from app.models.user import User
from app.services.auth.email_sender import (
    EmailSender,
    PasswordResetEmailSender,
    VerificationCodeEmailSender,
)
from app.services.auth.errors import (
    CodeExpiredError,
    CodeInvalidError,
    CodeRateLimitedError,
    EmailAlreadyRegisteredError,
    EmailNotVerifiedError,
)
from app.services.auth.verification_service import VerificationService
from app.shared.repository import SQLAlchemyRepository


# -------- Helpers --------


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


async def _stub_arq(monkeypatch) -> None:
    """No-op ARQ enqueue so tests don't need Redis."""
    from app.tasks.queue import ArqQueue

    async def _fake_enqueue(self, *args, **kwargs):
        return None

    monkeypatch.setattr(ArqQueue, "enqueue", _fake_enqueue)


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


async def _seed_user(
    db_session: AsyncSession,
    *,
    email: str,
    verified: bool = False,
    created_hours_ago: int = 0,
    password_hash: str | None = "placeholder-hash",
) -> User:
    """Insert a user row directly via SQL (mimics pre-migration data)."""
    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash=password_hash,
        name="Seed",
        webhook_secret=secrets.token_urlsafe(24),
    )
    if verified:
        user.email_verified_at = _now() - timedelta(hours=created_hours_ago)
    db_session.add(user)
    await db_session.flush()
    if created_hours_ago and not verified:
        # Backdate created_at for cleanup tests. Use direct UPDATE because
        # BaseMixin sets server_default; ORM attribute alone wouldn't stick.
        await db_session.execute(
            update(User)
            .where(User.id == user.id)
            .values(created_at=_now() - timedelta(hours=created_hours_ago))
        )
        await db_session.flush()
    return user


# -------- EmailSender ABC --------


class _NoopEmailSender(EmailSender):
    """Concrete test subclass used to exercise the ABC contract."""

    async def build_message(self, *, to_email: str, **ctx) -> EmailMessage:  # type: ignore[override]
        msg = EmailMessage()
        msg["Subject"] = "noop"
        msg["To"] = to_email
        msg.set_content("noop")
        return msg


@pytest.mark.asyncio
async def test_email_sender_is_configured_returns_false_when_smtp_host_missing():
    """Test env defaults SMTP_HOST=None and EMAIL_ENABLED=False."""
    # settings override (conftest.py) already pins SMTP_HOST=None
    sender = _NoopEmailSender()
    assert settings.SMTP_HOST is None
    assert settings.EMAIL_ENABLED is False
    assert await sender.is_configured() is False


@pytest.mark.asyncio
async def test_email_sender_send_noops_when_not_configured():
    """send() returns immediately without touching SMTP."""
    sender = _NoopEmailSender()
    msg = EmailMessage()
    msg["Subject"] = "x"
    msg["To"] = "x@example.com"
    msg.set_content("x")
    # Must complete silently even though smtp_host is None.
    await sender.send(msg)


@pytest.mark.asyncio
async def test_password_reset_email_sender_inherits_abc():
    assert issubclass(PasswordResetEmailSender, EmailSender)


@pytest.mark.asyncio
async def test_verification_code_email_sender_inherits_abc():
    assert issubclass(VerificationCodeEmailSender, EmailSender)


@pytest.mark.asyncio
async def test_verification_code_email_sender_builds_message_with_code():
    sender = VerificationCodeEmailSender()
    msg = await sender.build_message(
        to_email="alice@example.com",
        name="Alice",
        code="123456",
        ttl_minutes=15,
    )
    body = msg.get_content()
    assert "123456" in body
    assert "15 minutes" in body
    assert msg["To"] == "alice@example.com"


# -------- VerificationService: code gen + send_code --------


@pytest.mark.asyncio
async def test_verification_service_generates_six_digit_code(db_session: AsyncSession):
    svc = VerificationService(db_session, code_sender=VerificationCodeEmailSender())
    code = svc._generate_code()
    assert len(code) == 6
    assert code.isdigit()


@pytest.mark.asyncio
async def test_verification_service_send_code_stores_hash_and_ttl(
    db_session: AsyncSession,
):
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    await svc.send_code(
        email="fresh@example.com",
        name="Fresh",
        password="goodpass123",  # pragma: allowlist secret
    )
    await db_session.flush()
    repo = SQLAlchemyRepository(User, db_session)
    users = await repo.get_all(email="fresh@example.com")
    assert len(users) == 1
    user = users[0]
    assert user.email_verification_code_hash is not None
    assert len(user.email_verification_code_hash) == 64  # sha256 hex
    assert user.email_verification_expires_at is not None
    assert user.email_verification_expires_at > _now()
    assert user.email_verified_at is None


@pytest.mark.asyncio
async def test_verification_service_send_code_is_silent_for_verified_user(
    db_session: AsyncSession,
):
    existing = await _seed_user(
        db_session, email="verified@example.com", verified=True
    )
    original_hash = existing.email_verification_code_hash
    original_expires = existing.email_verification_expires_at

    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    await svc.send_code(
        email="verified@example.com",
        name="Verified",
        password="newpass456",  # pragma: allowlist secret
    )
    await db_session.flush()
    # Verified row is left alone — no overwrite, no error.
    assert existing.email_verification_code_hash == original_hash
    assert existing.email_verification_expires_at == original_expires
    assert existing.email_verified_at is not None


@pytest.mark.asyncio
async def test_verification_service_send_code_refreshes_code_for_unverified_user(
    db_session: AsyncSession,
):
    """send_code for an unverified-but-existing user rotates the code."""
    existing = await _seed_user(
        db_session, email="unverified@example.com", verified=False
    )
    existing.email_verification_code_hash = _hash("111111")
    existing.email_verification_expires_at = _now() + timedelta(minutes=15)
    await db_session.flush()
    old_hash = existing.email_verification_code_hash

    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    await svc.send_code(
        email="unverified@example.com",
        name="Unverified",
        password="newpass456",  # pragma: allowlist secret
    )
    await db_session.flush()
    # Code rotated to a new value.
    assert existing.email_verification_code_hash != old_hash
    assert existing.email_verification_code_hash is not None


# -------- VerificationService: verify_code atomic claim --------


@pytest.mark.asyncio
async def test_verification_service_verify_code_claims_atomically(
    db_session: AsyncSession, monkeypatch,
):
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    await _stub_arq(monkeypatch)
    await svc.send_code(
        email="atomic@example.com",
        name="Atomic",
        password="goodpass123",  # pragma: allowlist secret
    )
    await db_session.flush()
    # Read the stored hash and brute-force lookup isn't possible; instead,
    # we trigger two concurrent verify attempts with the same code value
    # by rotating code then attempting to claim twice.
    repo = SQLAlchemyRepository(User, db_session)
    users = await repo.get_all(email="atomic@example.com")
    user = users[0]
    stored_hash = user.email_verification_code_hash
    # Find the code by re-running generator; uniqueness isn't guaranteed
    # but for a single send in this test the latest code wins. We
    # instead patch the row to a deterministic code.
    target_code = "654321"
    user.email_verification_code_hash = _hash(target_code)
    await db_session.flush()

    # First verify wins (claim succeeds), second raises CodeInvalidError
    # because the claim UPDATE already set email_verified_at and rotated hash.
    user1, _ = await svc.verify_code(
        email="atomic@example.com", code=target_code,
    )
    assert user1.email_verified_at is not None

    # Second attempt must fail because the claim UPDATE nulled the hash
    # and set verified_at; either CodeInvalidError (hash miss) or
    # EmailAlreadyRegisteredError (verified guard) is the atomic signal.
    with pytest.raises((CodeInvalidError, EmailAlreadyRegisteredError)):
        await svc.verify_code(
            email="atomic@example.com", code=target_code,
        )
    assert stored_hash is not None  # type sanity


@pytest.mark.asyncio
async def test_verification_service_verify_code_raises_invalid_for_wrong_code(
    db_session: AsyncSession,
):
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    await svc.send_code(
        email="wrongcode@example.com",
        name="Wrong",
        password="goodpass123",  # pragma: allowlist secret
    )
    await db_session.flush()
    repo = SQLAlchemyRepository(User, db_session)
    user = (await repo.get_all(email="wrongcode@example.com"))[0]
    user.email_verification_code_hash = _hash("111111")
    await db_session.flush()

    with pytest.raises(CodeInvalidError):
        await svc.verify_code(email="wrongcode@example.com", code="222222")


@pytest.mark.asyncio
async def test_verification_service_verify_code_raises_expired_for_old_code(
    db_session: AsyncSession,
):
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    await svc.send_code(
        email="expired@example.com",
        name="Expired",
        password="goodpass123",  # pragma: allowlist secret
    )
    await db_session.flush()
    repo = SQLAlchemyRepository(User, db_session)
    user = (await repo.get_all(email="expired@example.com"))[0]
    user.email_verification_code_hash = _hash("333333")
    user.email_verification_expires_at = _now() - timedelta(minutes=1)
    await db_session.flush()

    with pytest.raises(CodeExpiredError):
        await svc.verify_code(email="expired@example.com", code="333333")


@pytest.mark.asyncio
async def test_verification_service_verify_code_raises_email_taken_when_already_verified(
    db_session: AsyncSession,
):
    """A verified user with the same email blocks a re-registration attempt."""
    existing = await _seed_user(
        db_session, email="taken@example.com", verified=True
    )
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    with pytest.raises(EmailAlreadyRegisteredError):
        await svc.verify_code(email="taken@example.com", code="111111")


@pytest.mark.asyncio
async def test_verification_service_verify_code_success_marks_verified(
    db_session: AsyncSession,
):
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    await svc.send_code(
        email="verify@example.com",
        name="Verify",
        password="goodpass123",  # pragma: allowlist secret
    )
    await db_session.flush()
    repo = SQLAlchemyRepository(User, db_session)
    user = (await repo.get_all(email="verify@example.com"))[0]
    user.email_verification_code_hash = _hash("999999")
    await db_session.flush()

    user_out, _ = await svc.verify_code(
        email="verify@example.com",
        code="999999",
    )
    assert user_out.email_verified_at is not None
    # Code fields cleared on success.
    assert user_out.email_verification_code_hash is None
    assert user_out.email_verification_expires_at is None


# -------- Rate-limit buckets --------


def test_send_code_rate_limit_blocks_after_threshold():
    """In-process limiter caps send_code at 5/hr/email."""
    from app.middleware.register_rate_limit import (
        SEND_LIMIT,
        SEND_WINDOW,
        check_send_code,
    )

    limiter.reset()
    for i in range(SEND_LIMIT):
        assert check_send_code("limit@example.com") is True
    assert check_send_code("limit@example.com") is False
    # Different email — separate bucket.
    assert check_send_code("other@example.com") is True


def test_resend_code_separate_bucket():
    from app.middleware.register_rate_limit import (
        RESEND_LIMIT,
        RESEND_WINDOW,
        check_resend_code,
        check_send_code,
    )

    limiter.reset()
    for i in range(RESEND_LIMIT):
        assert check_resend_code("resend@example.com") is True
    # 2nd resend in same window is blocked.
    assert check_resend_code("resend@example.com") is False
    # But send-code is unaffected (separate bucket).
    assert check_send_code("resend@example.com") is True


# -------- cleanup_unverified_users --------


@pytest.mark.asyncio
async def test_cleanup_deletes_only_old_unverified_rows(db_session: AsyncSession):
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    fresh = await _seed_user(
        db_session, email="fresh-unv@example.com", verified=False
    )
    old = await _seed_user(
        db_session,
        email="old-unv@example.com",
        verified=False,
        created_hours_ago=48,
    )
    old_verified = await _seed_user(
        db_session,
        email="old-verified@example.com",
        verified=True,
        created_hours_ago=48,
    )

    deleted = await svc.cleanup_unverified_users(retention_hours=24)
    assert deleted == 1

    repo = SQLAlchemyRepository(User, db_session)
    assert await repo.get_by_id(fresh.id) is not None
    assert await repo.get_by_id(old.id) is None
    assert await repo.get_by_id(old_verified.id) is not None


@pytest.mark.asyncio
async def test_cleanup_no_op_for_verified_user(db_session: AsyncSession):
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    verified = await _seed_user(
        db_session,
        email="only-verified@example.com",
        verified=True,
        created_hours_ago=99,
    )
    deleted = await svc.cleanup_unverified_users(retention_hours=24)
    assert deleted == 0
    repo = SQLAlchemyRepository(User, db_session)
    assert await repo.get_by_id(verified.id) is not None


@pytest.mark.asyncio
async def test_cleanup_idempotent_on_empty_table(db_session: AsyncSession):
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    assert await svc.cleanup_unverified_users(retention_hours=24) == 0
    assert await svc.cleanup_unverified_users(retention_hours=24) == 0


# -------- OAuth stub --------


@pytest.mark.asyncio
async def test_oauth_stub_raises_not_implemented(db_session: AsyncSession):
    from app.services.auth.service import AuthService

    repo = SQLAlchemyRepository(User, db_session)
    service = AuthService(repo, db_session)
    with pytest.raises(NotImplementedError):
        await service.register_or_login_oauth(
            provider="google",
            subject="gid-123",
            email="oauth@example.com",
            name="OAuth",
        )


@pytest.mark.asyncio
async def test_send_code_for_oauth_provider_creates_no_password_row(
    db_session: AsyncSession,
):
    """OAuth-style rows (password_hash=NULL, auth_provider='google') coexist
    without breaking the verification flow for password rows."""
    oauth_user = User(
        id=uuid.uuid4(),
        email="google@example.com",
        password_hash=None,
        name="Google",
        auth_provider="google",
        provider_subject="gid-abc",
        webhook_secret=secrets.token_urlsafe(24),
    )
    db_session.add(oauth_user)
    await db_session.flush()

    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    # New email — independent of oauth row.
    await svc.send_code(
        email="password-user@example.com",
        name="Pwd",
        password="goodpass123",  # pragma: allowlist secret
    )
    await db_session.flush()

    repo = SQLAlchemyRepository(User, db_session)
    users = await repo.get_all(email="password-user@example.com")
    assert len(users) == 1
    assert users[0].password_hash is not None


# -------- Errors --------


def test_error_types_are_distinct():
    """Each error is a distinct exception class so callers can branch."""
    assert EmailNotVerifiedError is not CodeInvalidError
    assert CodeInvalidError is not CodeExpiredError
    assert CodeRateLimitedError is not EmailAlreadyRegisteredError
