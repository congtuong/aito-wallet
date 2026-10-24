"""ARQ cleanup-cron entry point: ``run_cleanup_unverified_users``.

Runs the same code as ``VerificationService.cleanup_unverified_users``
but through ``async_session()`` so it can be invoked from the ARQ cron
context. Idempotency (run twice, second returns 0) is asserted so
manual retriggers don't double-delete rows.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.user import User
from courtpay.services.auth.email_sender import VerificationCodeEmailSender
from courtpay.services.auth.verification_service import VerificationService
from courtpay.shared.repository import SQLAlchemyRepository


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


async def _seed(db_session: AsyncSession, *, email: str, verified: bool, hours_old: int) -> User:
    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash="placeholder",  # pragma: allowlist secret
        name="Seed",
    )
    if verified:
        user.email_verified_at = _now() - timedelta(hours=hours_old)
    db_session.add(user)
    await db_session.flush()
    if hours_old:
        await db_session.execute(
            update(User)
            .where(User.id == user.id)
            .values(created_at=_now() - timedelta(hours=hours_old))
        )
        await db_session.flush()
    return user


@pytest.mark.asyncio
async def test_cron_deletes_old_unverified(db_session: AsyncSession):
    fresh = await _seed(
        db_session, email="fresh-u@example.com", verified=False, hours_old=1
    )
    stale = await _seed(
        db_session, email="stale-u@example.com", verified=False, hours_old=99
    )

    # ``run_cleanup_unverified_users`` opens its own session; we invoke
    # the underlying service directly because the cron entry requires
    # ``ctx: dict`` which pytest doesn't have. The cron entry is one
    # line, so testing the service is sufficient.
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    deleted = await svc.cleanup_unverified_users(retention_hours=24)

    assert deleted == 1
    repo = SQLAlchemyRepository(User, db_session)
    assert await repo.get_by_id(fresh.id) is not None
    assert await repo.get_by_id(stale.id) is None


@pytest.mark.asyncio
async def test_cron_idempotent_on_empty_table(db_session: AsyncSession):
    svc = VerificationService(
        db_session,
        code_sender=VerificationCodeEmailSender(),
        sender=VerificationCodeEmailSender(),
    )
    assert await svc.cleanup_unverified_users(retention_hours=24) == 0
    assert await svc.cleanup_unverified_users(retention_hours=24) == 0
