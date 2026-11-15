"""Outbox worker — drains pending notification deliveries.

Phase 03 of the outbox rewrite. ARQ cron job that runs every few seconds,
claims pending rows via ``FOR UPDATE SKIP LOCKED``, dispatches each
channel in parallel, and updates ``delivery_status`` with success /
retry / dead-letter state.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from courtpay.database import async_session
from courtpay.models.notification import Notification
from courtpay.services.notifications.dispatchers import (
    EmailDispatcher,
    InAppDispatcher,
    TelegramDispatcher,
)
from courtpay.services.notifications.outbox import (
    DEAD_LETTER,
    FAILED,
    PENDING,
    SENDING,
    SENT,
    SKIPPED,
    NotificationOutbox,
)
from courtpay.services.notifications.preferences import (
    EXTERNAL_CHANNELS,
    ChannelPreferences,
    load_member_preferences,
    preference_allows,
)
from courtpay.shared.time import now_utc

logger = logging.getLogger(__name__)

# Stop after this many rows per tick; the next 5-second tick continues.
MAX_ROWS_PER_TICK = 100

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


async def _deliver_one(
    dispatcher, notification: Notification, prepared: object, channel: str
) -> tuple[str, str | None]:
    """Run one channel's transport. Returns (channel, error_message_or_none)."""
    try:
        await dispatcher.deliver(notification, prepared)
        return (channel, None)
    except Exception as exc:
        return (channel, f"{type(exc).__name__}: {exc}")


async def process_notification_outbox(ctx: dict) -> None:
    """ARQ cron entry point — drain up to 100 due rows, one row at a time.

    Two things stop a tick from re-sending what another tick already sent:

    * one row is claimed per iteration, so the ``FOR UPDATE`` lock is never
      released early on rows this tick has not touched yet (a ``limit=100``
      claim releases every lock on the first ``commit()``);
    * each channel is flipped to ``sending`` in its own committed transaction
      *before* the message is handed to Telegram/SMTP. A worker that dies
      mid-send leaves a lease behind instead of a row that looks unsent, so the
      message is retried only once the lease expires.
    """
    async with async_session() as session:
        outbox = NotificationOutbox(session)
        for _ in range(MAX_ROWS_PER_TICK):
            rows = await outbox.claim_pending(limit=1)
            if not rows:
                return
            await _process_one(session, outbox, rows[0])
            await session.commit()


async def _process_one(
    session, outbox: NotificationOutbox, notification: Notification
) -> None:
    """Claim, dispatch and record the channels that are due on one row.

    Preferences are checked again here, not only at enqueue: a failed channel
    can sit in backoff for hours, and the user may turn it off in that window.
    Such a channel is recorded as terminal ``skipped`` so it is never sent and
    never claimed again.
    """
    claims: dict[str, str] = {}
    preferences: ChannelPreferences | None = None
    for channel in _dispatchable_channels(notification):
        if channel in EXTERNAL_CHANNELS and notification.member_id is not None:
            if preferences is None:
                preferences = await load_member_preferences(
                    session, notification.member_id
                )
            if not preference_allows(preferences, channel):
                await outbox.mark_status(
                    notification,
                    channel,
                    SKIPPED,
                    error="disabled_by_user_preference",
                )
                continue

        dispatcher_cls = CHANNEL_DISPATCHERS.get(channel)
        if dispatcher_cls is None:
            # Terminal, and still under the row lock this tick took.
            await outbox.mark_status(
                notification, channel, DEAD_LETTER, error=f"unknown channel {channel}"
            )
            continue
        claims[channel] = await outbox.begin_dispatch(notification, channel)

    # 1. Durable claim. Committing here is what makes the claim real: a
    #    concurrent tick now sees ``sending`` instead of a pending channel,
    #    and a crash after this point cannot look like "never sent".
    await session.commit()
    if not claims:
        return

    # 2. Resolve each recipient serially: one AsyncSession cannot be used by
    #    two coroutines, and the previous connection was released by the claim
    #    commit, so concurrent prepares would fight over the pool.
    dispatchers: dict[str, object] = {}
    prepared: dict[str, object] = {}
    errors: dict[str, str] = {}
    for channel in claims:
        dispatcher = CHANNEL_DISPATCHERS[channel](session)
        dispatchers[channel] = dispatcher
        try:
            prepared[channel] = await dispatcher.prepare(notification)
        except Exception as exc:
            errors[channel] = f"{type(exc).__name__}: {exc}"

    # 3. Transport in parallel — deliver() never touches the database — then
    #    record each outcome under the row lock (only while the claim token
    #    still matches).
    tasks = [
        _deliver_one(dispatchers[channel], notification, prepared[channel], channel)
        for channel in prepared
    ]
    results = await asyncio.gather(*tasks, return_exceptions=False) if tasks else []
    results.extend(errors.items())
    for channel, error in results:
        await outbox.finalize(
            notification.id,
            channel,
            claims[channel],
            lambda entry, failure=error: _transition_entry(entry, failure),
        )
        # One commit per channel keeps the window between "sent" and "recorded"
        # as small as the transport allows.
        await session.commit()


def _dispatchable_channels(notification: Notification) -> list[str]:
    """Channels this worker may send now.

    Mirrors ``outbox._channel_due_clause``: pending/failed whose backoff has
    elapsed, plus ``sending`` claims whose lease expired (the worker that held
    them died before recording an outcome).
    """
    now = now_utc()
    channels: list[str] = []
    for channel, entry in (notification.delivery_status or {}).items():
        if not isinstance(entry, dict):
            continue
        status = entry.get("status")
        if status in (PENDING, FAILED) and _retry_due(entry.get("next_retry_at"), now):
            channels.append(channel)
        elif status == SENDING and _lease_expired(entry.get("lease_expires_at"), now):
            channels.append(channel)
    return channels


def _lease_expired(lease_expires_at: str | None, now: datetime) -> bool:
    """Whether an in-flight claim has outlived its lease.

    A missing lease on a ``sending`` entry is treated as expired: the entry
    predates the lease field, so no worker can still be sending it.
    """
    if not lease_expires_at:
        return True
    try:
        expires_at = datetime.fromisoformat(lease_expires_at)
    except (TypeError, ValueError):
        return True
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= now


def _retry_due(next_retry_at: str | None, now: datetime) -> bool:
    """Whether a channel's backoff window has elapsed."""
    if not next_retry_at:
        return True
    try:
        retry_at = datetime.fromisoformat(next_retry_at)
    except (TypeError, ValueError):
        return True
    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=timezone.utc)
    return retry_at <= now


def _transition_entry(entry: dict, error: str | None) -> dict:
    """The next state of one channel after a dispatch attempt.

    Pure: the caller re-reads the stored entry under the row lock and merges
    this result, so a concurrent claim on another channel is never lost.
    """
    entry = dict(entry)
    entry["claim_id"] = None
    entry["lease_expires_at"] = None

    if error is None:
        entry["status"] = SENT
        entry["delivered_at"] = now_utc().isoformat()
        entry["last_error"] = None
        return entry

    entry["last_error"] = error
    attempts = int(entry.get("attempts", 0)) + 1
    entry["attempts"] = attempts
    if attempts > MAX_ATTEMPTS:
        entry["status"] = DEAD_LETTER
        return entry

    entry["status"] = PENDING
    retry_at = compute_next_retry_at(attempts)
    entry["next_retry_at"] = retry_at.isoformat() if retry_at else None
    return entry
