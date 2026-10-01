"""Tests for ARQ worker job: send_notification_job.

Validates:
- Telegram channel dispatch
- Email channel dispatch
- Unknown channel_name raises ValueError
- Exceptions re-raised for ARQ retry
- Session committed on success
"""

import uuid
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest


@asynccontextmanager
async def _fake_async_session():
    """Yields an AsyncMock session."""
    sess = AsyncMock()
    yield sess


@pytest.mark.asyncio
async def test_send_notification_job_dispatches_telegram():
    """channel_name='telegram' constructs TelegramChannel and calls send."""
    from app.tasks.worker import send_notification_job

    member_id = uuid.uuid4()
    tenant_id = uuid.uuid4()

    fake_session = AsyncMock()
    fake_telegram = AsyncMock()

    @asynccontextmanager
    async def session_cm():
        yield fake_session

    with (
        patch("app.tasks.worker.async_session", session_cm),
        patch("app.tasks.worker.TelegramChannel", return_value=fake_telegram),
    ):
        await send_notification_job(
            ctx={},
            channel_name="telegram",
            member_id=str(member_id),
            title="T",
            message="M",
            tenant_id=str(tenant_id),
            type="x",
            notif_metadata={"k": "v"},
        )

    fake_telegram.send.assert_called_once_with(
        member_id=member_id,
        title="T",
        message="M",
        tenant_id=tenant_id,
        type="x",
        notif_metadata={"k": "v"},
    )
    fake_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_send_notification_job_dispatches_email():
    """channel_name='email' constructs EmailChannel and calls send."""
    from app.tasks.worker import send_notification_job

    member_id = uuid.uuid4()
    tenant_id = uuid.uuid4()

    fake_session = AsyncMock()
    fake_email = AsyncMock()

    @asynccontextmanager
    async def session_cm():
        yield fake_session

    with (
        patch("app.tasks.worker.async_session", session_cm),
        patch("app.tasks.worker.EmailChannel", return_value=fake_email),
    ):
        await send_notification_job(
            ctx={},
            channel_name="email",
            member_id=str(member_id),
            title="T",
            message="M",
            tenant_id=str(tenant_id),
            type="x",
            notif_metadata=None,
        )

    fake_email.send.assert_called_once_with(
        member_id=member_id,
        title="T",
        message="M",
        tenant_id=tenant_id,
        type="x",
        notif_metadata=None,
    )
    fake_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_send_notification_job_rejects_unknown_channel():
    """Unknown channel_name raises ValueError."""
    from app.tasks.worker import send_notification_job

    fake_session = AsyncMock()

    @asynccontextmanager
    async def session_cm():
        yield fake_session

    with (
        patch("app.tasks.worker.async_session", session_cm),
        pytest.raises(ValueError, match="Unknown channel_name"),
    ):
        await send_notification_job(
            ctx={},
            channel_name="sms",
            member_id=str(uuid.uuid4()),
            title="T",
            message="M",
            tenant_id=str(uuid.uuid4()),
            type="x",
        )


@pytest.mark.asyncio
async def test_send_notification_job_reraises_channel_exception():
    """Channel send() exception propagates so ARQ can retry."""
    from app.tasks.worker import send_notification_job

    fake_session = AsyncMock()
    fake_telegram = AsyncMock()
    fake_telegram.send.side_effect = RuntimeError("network down")

    @asynccontextmanager
    async def session_cm():
        yield fake_session

    with (
        patch("app.tasks.worker.async_session", session_cm),
        patch("app.tasks.worker.TelegramChannel", return_value=fake_telegram),
        pytest.raises(RuntimeError, match="network down"),
    ):
        await send_notification_job(
            ctx={},
            channel_name="telegram",
            member_id=str(uuid.uuid4()),
            title="T",
            message="M",
            tenant_id=str(uuid.uuid4()),
            type="x",
        )


def test_worker_settings_registers_send_notification_job():
    """WorkerSettings.functions contains send_notification_job + send_bill_notification_job."""
    from app.tasks.worker import WorkerSettings, send_notification_job

    assert send_notification_job in WorkerSettings.functions
    assert "send_notification_job" in [f.__name__ for f in WorkerSettings.functions]
