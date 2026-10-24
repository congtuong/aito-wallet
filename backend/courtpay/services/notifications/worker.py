"""Outbox worker — drains pending notification deliveries.

Phase 03 of the outbox rewrite. ARQ cron job that runs every few seconds,
claims pending rows via ``FOR UPDATE SKIP LOCKED``, dispatches each
channel in parallel, and updates ``delivery_status`` with success /
retry / dead-letter state.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Awaitable

from courtpay.database import async_session
from courtpay.models.notification import Notification
from courtpay.shared.time import now_utc
from courtpay.services.notifications.dispatchers import (
    EmailDispatcher,
    InAppDispatcher,
    TelegramDispatcher,
)
from courtpay.services.notifications.outbox import (
    DEAD_LETTER,
    SENT,
    NotificationOutbox,
)

logger = logging.getLogger(__name__)

# Exponential backoff: 1m → 5m → 30m → 2h → 12h, then dead-letter.
BACKOFF_SCHEDULE: list[timedelta] = [
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=30),
    timedelta(hours=2),
    timedelta(hours=12),
]

MAX_ATTEMPTS = len(BACKOFF_SCHEDULE)

CHANNEL_DISPATCHERS: dict[str, type] = {
    "in_app": InAppDispatcher,
    "telegram": TelegramDispatcher,
    "email": EmailDispatcher,
}


def compute_next_retry_at(
    attempts: int, *, now: datetime | None = None
) -> datetime | None:
    """Return ``now + BACKOFF_SCHEDULE[attempts-1]`` or None if dead-letter."""
    if attempts < 1 or attempts > MAX_ATTEMPTS:
        return None
    base = now or now_utc()
    return base + BACKOFF_SCHEDULE[attempts - 1]


async def _dispatch_one(
    dispatcher, notification: Notification, channel: str
) -> tuple[str, str | None]:
    """Dispatch one channel. Returns (channel, error_message_or_none)."""
    try:
        await dispatcher.dispatch(notification)
        return (channel, None)
    except Exception as exc:
        return (channel, f"{type(exc).__name__}: {exc}")


async def process_notification_outbox(ctx: dict) -> None:
    """ARQ cron entry point — drain up to 100 pending rows in parallel."""
    async with async_session() as session:
        outbox = NotificationOutbox(session)
        rows = await outbox.claim_pending(limit=100)
        if not rows:
            return

        for notif in rows:
            await _process_one(session, outbox, notif)
            await session.commit()


async def _process_one(
    session, outbox: NotificationOutbox, notification: Notification
) -> None:
    """Dispatch all pending channels on one notification."""
    pending_channels = _pending_channels(notification)
    if not pending_channels:
        return

    tasks = await _dispatch_pending_channels(
        session, outbox, notification, pending_channels
    )

    results = await asyncio.gather(*tasks, return_exceptions=False)
    for channel, error in results:
        await _apply_dispatch_result(session, outbox, notification, channel, error)


def _pending_channels(notification: Notification) -> list[str]:
    """Channels on this notification that still need a delivery attempt."""
    return [
        ch
        for ch, entry in (notification.delivery_status or {}).items()
        if isinstance(entry, dict) and entry.get("status") in ("pending", "failed")
    ]


async def _dispatch_pending_channels(
    session,
    outbox: NotificationOutbox,
    notification: Notification,
    pending_channels: list[str],
) -> list[Awaitable[tuple[str, str | None]]]:
    """Build the dispatch tasks; unknown channels are dead-lettered inline."""
    tasks: list[Awaitable[tuple[str, str | None]]] = []
    for ch in pending_channels:
        dispatcher_cls = CHANNEL_DISPATCHERS.get(ch)
        if dispatcher_cls is None:
            await outbox.mark_status(
                notification, ch, DEAD_LETTER, error=f"unknown channel {ch}"
            )
            continue
        dispatcher = dispatcher_cls(session)
        tasks.append(_dispatch_one(dispatcher, notification, ch))
    return tasks


async def _apply_dispatch_result(
    session,
    outbox: NotificationOutbox,
    notification: Notification,
    channel: str,
    error: str | None,
) -> None:
    """Record the outcome of one channel dispatch."""
    if error is None:
        await outbox.mark_status(notification, channel, SENT)
        return

    next_attempts = _next_attempt_count(notification, channel)

    if next_attempts > MAX_ATTEMPTS:
        await outbox.mark_status(notification, channel, DEAD_LETTER, error=error)
        return

    # Mark failed first to bump attempts + record error, then set
    # next_retry_at via a direct dict update.
    await outbox.mark_status(notification, channel, "pending", error=error)
    await _set_next_retry_at(session, notification, channel, next_attempts)


def _next_attempt_count(notification: Notification, channel: str) -> int:
    """Number of attempts that will be recorded for this failed dispatch."""
    entry = notification.delivery_status.get(channel) or {}
    attempts_so_far = int(entry.get("attempts", 0))
    return attempts_so_far + 1


async def _set_next_retry_at(
    session,
    notification: Notification,
    channel: str,
    next_attempts: int,
) -> None:
    """Stamp the next retry time onto the channel's delivery status entry."""
    retry_at = compute_next_retry_at(next_attempts)
    # mutate via reassignment to trigger JSONB change detection
    status_map = dict(notification.delivery_status)
    entry = dict(status_map.get(channel) or {})
    entry["next_retry_at"] = retry_at.isoformat() if retry_at else None
    status_map[channel] = entry
    notification.delivery_status = status_map
    await session.flush()
