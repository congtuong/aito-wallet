"""Tests for the notification outbox worker.

Phase 03:
- exponential backoff schedule (1m → 5m → 30m → 2h → 12h)
- process_notification_outbox drains pending rows in parallel
- per-channel isolation (one channel failing doesn't block others)
- dead-letter after max attempts
- success path marks channel sent
"""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from courtpay.models.notification import Notification
from courtpay.services.notifications.outbox import (
    DEAD_LETTER,
    FAILED,
    PENDING,
    SENT,
    NotificationOutbox,
)
from courtpay.services.notifications.worker import (
    BACKOFF_SCHEDULE,
    compute_next_retry_at,
    process_notification_outbox,
)


# --- backoff schedule --------------------------------------------------------


def test_backoff_schedule_is_five_steps():
    """Schedule has 5 retry slots before dead-letter."""
    assert len(BACKOFF_SCHEDULE) == 5


def test_backoff_schedule_progression():
    """Steps progress: 1m, 5m, 30m, 2h, 12h."""
    assert BACKOFF_SCHEDULE == [
        timedelta(minutes=1),
        timedelta(minutes=5),
        timedelta(minutes=30),
        timedelta(hours=2),
        timedelta(hours=12),
    ]


def test_compute_next_retry_at_uses_schedule():
    """compute_next_retry_at returns now+step[attempts-1]."""
    now = datetime(2026, 10, 1, 12, 0, 0, tzinfo=timezone.utc)
    assert compute_next_retry_at(1, now=now) == now + timedelta(minutes=1)
    assert compute_next_retry_at(3, now=now) == now + timedelta(minutes=30)
    assert compute_next_retry_at(5, now=now) == now + timedelta(hours=12)


def test_compute_next_retry_at_returns_none_after_schedule():
    """compute_next_retry_at returns None when attempts exceed schedule (dead-letter)."""
    now = datetime(2026, 10, 1, 12, 0, 0, tzinfo=timezone.utc)
    assert compute_next_retry_at(6, now=now) is None
    assert compute_next_retry_at(99, now=now) is None


# --- worker processing -------------------------------------------------------


@pytest.mark.asyncio
async def test_worker_drains_pending_rows(db_session):
    """Worker iterates pending rows and dispatches in parallel."""
    tenant_id = uuid.uuid4()
    outbox = NotificationOutbox(db_session)
    notif = await outbox.enqueue(
        tenant_id=tenant_id, member_id=None, type="x", title="T", message="M",
        notif_metadata=None, channels=("in_app", "telegram"),
    )

    fake_tg = MagicMock()
    fake_tg.prepare = AsyncMock(return_value=None)
    fake_tg.deliver = AsyncMock(return_value=None)
    in_app = MagicMock()
    in_app.prepare = AsyncMock(return_value=None)
    in_app.deliver = AsyncMock(return_value=None)

    in_app_cls = MagicMock(return_value=in_app)
    tg_cls = MagicMock(return_value=fake_tg)

    with (
        patch("courtpay.services.notifications.worker.async_session") as session_cm,
        patch.dict(
            "courtpay.services.notifications.worker.CHANNEL_DISPATCHERS",
            {"in_app": in_app_cls, "telegram": tg_cls},
        ),
    ):
        session_cm.return_value.__aenter__ = AsyncMock(return_value=db_session)
        session_cm.return_value.__aexit__ = AsyncMock(return_value=None)
        await process_notification_outbox(ctx={})

    in_app.deliver.assert_awaited_once_with(notif, None)
    fake_tg.deliver.assert_awaited_once_with(notif, None)

    await db_session.refresh(notif)
    assert notif.delivery_status["in_app"]["status"] == SENT
    assert notif.delivery_status["telegram"]["status"] == SENT


@pytest.mark.asyncio
async def test_worker_marks_failed_and_sets_next_retry_on_channel_error(db_session):
    """When one channel raises, mark pending with error + backoff; other channels still succeed."""
    tenant_id = uuid.uuid4()
    outbox = NotificationOutbox(db_session)
    notif = await outbox.enqueue(
        tenant_id=tenant_id, member_id=None, type="x", title="T", message="M",
        notif_metadata=None, channels=("in_app", "telegram"),
    )

    in_app = MagicMock()
    in_app.prepare = AsyncMock(return_value=None)
    in_app.deliver = AsyncMock(return_value=None)
    fake_tg = MagicMock()
    fake_tg.prepare = AsyncMock(return_value=None)
    fake_tg.deliver = AsyncMock(side_effect=RuntimeError("tg down"))

    in_app_cls = MagicMock(return_value=in_app)
    tg_cls = MagicMock(return_value=fake_tg)

    with (
        patch("courtpay.services.notifications.worker.async_session") as session_cm,
        patch.dict(
            "courtpay.services.notifications.worker.CHANNEL_DISPATCHERS",
            {"in_app": in_app_cls, "telegram": tg_cls},
        ),
        patch("courtpay.config.settings.TELEGRAM_BOT_TOKEN", "tok"),
    ):
        session_cm.return_value.__aenter__ = AsyncMock(return_value=db_session)
        session_cm.return_value.__aexit__ = AsyncMock(return_value=None)
        await process_notification_outbox(ctx={})

    await db_session.refresh(notif)
    assert notif.delivery_status["in_app"]["status"] == SENT
    # Failed channel stays "pending" (ready for next retry) with attempts++ and error recorded.
    assert notif.delivery_status["telegram"]["status"] == "pending"
    assert notif.delivery_status["telegram"]["last_error"] == "RuntimeError: tg down"
    assert notif.delivery_status["telegram"]["attempts"] == 1
    assert notif.delivery_status["telegram"]["next_retry_at"] is not None


@pytest.mark.asyncio
async def test_worker_dead_letters_after_max_attempts(db_session):
    """After 5 failed attempts the channel is marked dead_letter with no next retry."""
    tenant_id = uuid.uuid4()
    outbox = NotificationOutbox(db_session)
    notif = await outbox.enqueue(
        tenant_id=tenant_id, member_id=None, type="x", title="T", message="M",
        notif_metadata=None, channels=("telegram",),
    )
    # Simulate 5 prior failures (attempts already at 5 after 5th mark_status call).
    for _ in range(5):
        await outbox.mark_status(notif, "telegram", FAILED, error="boom")
    await db_session.refresh(notif)
    assert notif.delivery_status["telegram"]["attempts"] == 5

    fake_tg = MagicMock()
    fake_tg.prepare = AsyncMock(return_value=None)
    fake_tg.deliver = AsyncMock(side_effect=RuntimeError("still down"))

    tg_cls = MagicMock(return_value=fake_tg)

    with (
        patch("courtpay.services.notifications.worker.async_session") as session_cm,
        patch.dict(
            "courtpay.services.notifications.worker.CHANNEL_DISPATCHERS",
            {"telegram": tg_cls},
        ),
        patch("courtpay.config.settings.TELEGRAM_BOT_TOKEN", "tok"),
    ):
        session_cm.return_value.__aenter__ = AsyncMock(return_value=db_session)
        session_cm.return_value.__aexit__ = AsyncMock(return_value=None)
        await process_notification_outbox(ctx={})

    await db_session.refresh(notif)
    assert notif.delivery_status["telegram"]["status"] == DEAD_LETTER
    assert notif.delivery_status["telegram"]["next_retry_at"] is None


@pytest.mark.asyncio
async def test_worker_no_op_when_no_pending(db_session):
    """Empty outbox → no dispatch calls, no errors."""
    fake_tg = MagicMock()
    fake_tg.prepare = AsyncMock(return_value=None)
    fake_tg.deliver = AsyncMock(return_value=None)
    tg_cls = MagicMock(return_value=fake_tg)

    with (
        patch("courtpay.services.notifications.worker.async_session") as session_cm,
        patch.dict(
            "courtpay.services.notifications.worker.CHANNEL_DISPATCHERS",
            {"telegram": tg_cls},
        ),
    ):
        session_cm.return_value.__aenter__ = AsyncMock(return_value=db_session)
        session_cm.return_value.__aexit__ = AsyncMock(return_value=None)
        await process_notification_outbox(ctx={})

    fake_tg.deliver.assert_not_awaited()


# --- in-flight lease (at-most-once for a live claim) -------------------------


def _lease(minutes: float) -> str:
    return (
        datetime.now(timezone.utc) + timedelta(minutes=minutes)
    ).isoformat()


async def _run_tick(db_session, fake_tg):
    tg_cls = MagicMock(return_value=fake_tg)
    with (
        patch("courtpay.services.notifications.worker.async_session") as session_cm,
        patch.dict(
            "courtpay.services.notifications.worker.CHANNEL_DISPATCHERS",
            {"telegram": tg_cls},
        ),
    ):
        session_cm.return_value.__aenter__ = AsyncMock(return_value=db_session)
        session_cm.return_value.__aexit__ = AsyncMock(return_value=None)
        await process_notification_outbox(ctx={})


@pytest.mark.asyncio
async def test_in_flight_claim_is_not_dispatched(db_session):
    """A live ``sending`` lease suppresses a second send of the same message."""
    notif = await NotificationOutbox(db_session).enqueue(
        tenant_id=uuid.uuid4(),
        member_id=None,
        type="x",
        title="T",
        message="M",
        notif_metadata=None,
        channels=("telegram",),
    )
    notif.delivery_status = {
        "telegram": {
            "status": "sending",
            "attempts": 0,
            "next_retry_at": None,
            "lease_expires_at": _lease(4),
            "delivered_at": None,
            "last_error": None,
        }
    }
    await db_session.flush()

    fake_tg = MagicMock()
    fake_tg.prepare = AsyncMock(return_value=None)
    fake_tg.deliver = AsyncMock(return_value=None)
    await _run_tick(db_session, fake_tg)

    fake_tg.deliver.assert_not_awaited()


@pytest.mark.asyncio
async def test_expired_claim_is_dispatched_again(db_session):
    """A ``sending`` claim whose lease expired is a crashed worker: retry it."""
    notif = await NotificationOutbox(db_session).enqueue(
        tenant_id=uuid.uuid4(),
        member_id=None,
        type="x",
        title="T",
        message="M",
        notif_metadata=None,
        channels=("telegram",),
    )
    notif.delivery_status = {
        "telegram": {
            "status": "sending",
            "attempts": 0,
            "next_retry_at": None,
            "lease_expires_at": _lease(-1),
            "delivered_at": None,
            "last_error": None,
        }
    }
    await db_session.flush()

    fake_tg = MagicMock()
    fake_tg.prepare = AsyncMock(return_value=None)
    fake_tg.deliver = AsyncMock(return_value=None)
    await _run_tick(db_session, fake_tg)

    fake_tg.deliver.assert_awaited_once_with(notif, None)
    await db_session.refresh(notif)
    assert notif.delivery_status["telegram"]["status"] == SENT
    assert notif.delivery_status["telegram"]["lease_expires_at"] is None


@pytest.mark.asyncio
async def test_successful_send_clears_the_lease(db_session):
    """After a send the claim is released and the attempt is not counted."""
    notif = await NotificationOutbox(db_session).enqueue(
        tenant_id=uuid.uuid4(),
        member_id=None,
        type="x",
        title="T",
        message="M",
        notif_metadata=None,
        channels=("telegram",),
    )

    seen_status: list[str] = []

    async def deliver(notification, prepared):
        seen_status.append(notification.delivery_status["telegram"]["status"])

    fake_tg = MagicMock()
    fake_tg.prepare = AsyncMock(return_value=None)
    fake_tg.deliver = deliver
    await _run_tick(db_session, fake_tg)

    assert seen_status == ["sending"]
    await db_session.refresh(notif)
    entry = notif.delivery_status["telegram"]
    assert entry["status"] == SENT
    assert entry["lease_expires_at"] is None
    assert entry["attempts"] == 0
    assert entry["delivered_at"] is not None
