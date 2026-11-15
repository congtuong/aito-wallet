"""Notification outbox — transactional writer + claim/mark for worker drain.

Replaces the channel-strategy + composite/deferred fan-out. Domain code calls
``enqueue`` inside the same transaction as the business event; the row carries
per-channel ``delivery_status`` JSONB; a worker (Phase 03) claims pending
deliveries via ``FOR UPDATE SKIP LOCKED`` and dispatches them in parallel.

Per-channel entry shape::

    {"status": "pending|sending|sent|failed|dead_letter",
     "attempts": int,
     "next_retry_at": iso8601 | None,
     "lease_expires_at": iso8601 | None,
     "delivered_at": iso8601 | None,
     "last_error": str | None}

``sending`` is a durable claim written in its own committed transaction
*before* the message leaves the process. A crash between the claim and the
status write therefore leaves the channel ``sending`` with a lease instead of
re-sending on the next tick; the lease expiry turns it back into a retry.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.notification import Notification
from courtpay.services.notifications.actions import (
    ACTION_SPECS,
    links_for,
    target_for,
)
from courtpay.services.notifications.preferences import (
    ChannelPreferences,
    effective_channels,
    load_member_preferences,
)
from courtpay.shared.time import now_utc

CHANNELS = ("in_app", "telegram", "email")
PENDING = "pending"
SENDING = "sending"
SENT = "sent"
FAILED = "failed"
DEAD_LETTER = "dead_letter"
# Terminal: the user opted out after the row was written, so this channel must
# never be claimed or retried. It is deliberately absent from ``CHANNELS``,
# whose entries are the ones the worker may pick up.
SKIPPED = "skipped"

# How long a ``sending`` claim suppresses another attempt. It has to exceed a
# single channel send (Telegram's HTTP timeout is 10s) with room to spare, so a
# slow send is never started twice; only a crashed worker reaches the expiry.
DISPATCH_LEASE_SECONDS = 300


def _empty_entry() -> dict:
    """Default entry for a freshly-enqueued channel."""
    return {
        "status": PENDING,
        "attempts": 0,
        "next_retry_at": None,
        "claim_id": None,
        "lease_expires_at": None,
        "delivered_at": None,
        "last_error": None,
    }


def _channel_due_clause(channel: str, now: datetime):
    """SQL predicate: ``channel`` may be dispatched now.

    Two shapes count as due: a pending/failed channel whose backoff has
    elapsed, and a ``sending`` claim whose lease expired (the worker died
    between claiming and recording an outcome).

    Kept in SQL so ``claim_pending`` applies eligibility *before* ordering and
    limiting — terminal rows can never crowd a due row out of the batch.
    Timestamps are ISO-8601 UTC strings; lexicographic comparison is
    chronological for that format on both PostgreSQL and SQLite.
    """
    entry = Notification.delivery_status[channel]
    status = entry["status"].as_string()
    retry_at = entry["next_retry_at"].as_string()
    lease = entry["lease_expires_at"].as_string()
    return or_(
        and_(
            status.in_((PENDING, FAILED)),
            or_(retry_at.is_(None), retry_at <= now.isoformat()),
        ),
        and_(
            status == SENDING,
            lease.isnot(None),
            lease <= now.isoformat(),
        ),
    )


class NotificationOutbox:
    """Outbox writer for the notifications table.

    Call ``enqueue`` inside the same transaction as the domain event that
    triggers the notification. The worker calls ``claim_pending`` and
    ``mark_status``.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        # Producers often enqueue a batch (one row per debtor/voter) with the
        # same outbox instance. Resolving each recipient's preferences once
        # keeps that loop from paying three lookups per row.
        self._preferences_cache: dict[uuid.UUID, ChannelPreferences] = {}

    async def enqueue(
        self,
        *,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID | None,
        type: str,
        title: str,
        message: str | None,
        notif_metadata: dict | None,
        channels: Iterable[str],
    ) -> Notification:
        """Insert a Notification row with every deliverable channel pending.

        The producer names the channels it wants; this writer intersects that
        with the recipient's preferences and the transports that can actually
        reach the account. In-app is always present for a member, so a member
        who disabled email/Telegram still receives the notification.

        The row also carries ``links`` (app + portal destinations); producers
        no longer hand-build URLs, so a notification can never point at a route
        that does not exist.
        """
        requested = tuple(dict.fromkeys(channels))
        if member_id is not None:
            preferences = self._preferences_cache.get(member_id)
            if preferences is None:
                preferences = await load_member_preferences(self.session, member_id)
                self._preferences_cache[member_id] = preferences
            requested = effective_channels(requested, preferences)

        notif_metadata = dict(notif_metadata or {})
        links = links_for(type, tenant_id, notif_metadata)
        if links is not None:
            notif_metadata["links"] = links
        if type in ACTION_SPECS and target_for(type, notif_metadata) is None:
            raise ValueError(
                f"{type} notification needs its target id in notif_metadata"
            )
        delivery_status = {ch: _empty_entry() for ch in requested}
        notif = Notification(
            tenant_id=tenant_id,
            member_id=member_id,
            type=type,
            title=title,
            message=message,
            notif_metadata=notif_metadata,
            is_read=False,
            delivery_status=delivery_status,
        )
        self.session.add(notif)
        await self.session.flush()

        # Same transaction: an actionable notification and its link rows are
        # all-or-nothing.
        from courtpay.services.notifications.actions import store as action_store

        await action_store.mint_for(self.session, notif)
        return notif

    async def claim_pending(self, *, limit: int = 100) -> list[Notification]:
        """Return up to ``limit`` rows with a due pending/failed channel.

        Eligibility (channel status + retry time) is evaluated by the database
        before ``ORDER BY``/``LIMIT``, so terminal or still-backing-off rows
        never starve deliverable ones. Uses ``FOR UPDATE SKIP LOCKED`` so
        multiple workers can drain in parallel without blocking each other.
        """
        now = now_utc()
        eligible = or_(*(_channel_due_clause(ch, now) for ch in CHANNELS))
        stmt = (
            select(Notification)
            .where(eligible)
            .order_by(Notification.created_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def begin_dispatch(self, notification: Notification, channel: str) -> str:
        """Claim one channel for this worker and return the claim token.

        The caller must hold the row (``claim_pending``) and commit right after
        the claims: the ``sending`` entry plus its lease is what tells every
        other worker that this message is already on its way.
        """
        claim_id = uuid.uuid4().hex
        status_map = dict(notification.delivery_status or {})
        entry = dict(status_map.get(channel) or _empty_entry())
        entry["status"] = SENDING
        entry["claim_id"] = claim_id
        entry["lease_expires_at"] = dispatch_lease_deadline().isoformat()
        status_map[channel] = entry
        notification.delivery_status = status_map
        await self.session.flush()
        return claim_id

    async def finalize(
        self,
        notification_id: uuid.UUID,
        channel: str,
        claim_id: str,
        decide: Callable[[dict], dict | None],
    ) -> bool:
        """Write one channel's outcome, but only while this worker owns it.

        The row is re-read under ``FOR UPDATE`` with ``populate_existing`` so
        the merge happens against what is actually stored, not the copy this
        worker loaded before the send. Another worker may have claimed a
        *different* channel of the same row in the meantime (its own backoff
        expired); replacing the whole map from stale memory would reset that
        channel's claim — the lost update that re-sends a message. Here only
        the owned channel is written.

        Returns False when the claim is gone (reassigned after a lease expiry,
        or finalised by another worker): the send is then recorded as a
        duplicate and dropped rather than overwriting the newer state.
        """
        stmt = (
            select(Notification)
            .where(Notification.id == notification_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        fresh = (await self.session.execute(stmt)).scalar_one_or_none()
        if fresh is None:
            return False

        status_map = dict(fresh.delivery_status or {})
        entry = dict(status_map.get(channel) or {})
        if entry.get("claim_id") != claim_id:
            return False

        updated = decide(entry)
        if updated is None:
            return False

        status_map[channel] = updated
        fresh.delivery_status = status_map
        await self.session.flush()
        return True

    async def mark_status(
        self,
        notification: Notification,
        channel: str,
        status: str,
        *,
        error: str | None = None,
    ) -> None:
        """Update the JSONB entry for one channel on one notification.

        ``status`` should be one of ``pending``, ``sending``, ``sent``,
        ``failed``, ``dead_letter``, ``skipped``. ``error`` records
        ``last_error`` and bumps ``attempts``. ``sending`` stamps the dispatch
        lease and leaves the attempt count alone: the attempt is only counted
        once it fails. ``skipped`` is terminal and records why without counting
        an attempt — the user disabled the channel, no transport ran.
        """
        # Reassign to trigger SQLAlchemy JSONB change detection on the
        # plain dict (no MutableDict.as_mutable wrapper used).
        status_map = dict(notification.delivery_status)
        entry = dict(status_map.get(channel) or _empty_entry())

        entry["status"] = status
        if status == SKIPPED:
            entry["last_error"] = error
            entry["next_retry_at"] = None
            entry["lease_expires_at"] = None
        elif error is not None:
            entry["last_error"] = error
            entry["attempts"] = int(entry.get("attempts", 0)) + 1
        if status == SENDING:
            entry["lease_expires_at"] = dispatch_lease_deadline().isoformat()
        elif status == SENT:
            entry["delivered_at"] = now_utc().isoformat()
            entry["last_error"] = None
            entry["lease_expires_at"] = None
        elif status in (PENDING, FAILED, DEAD_LETTER):
            # The attempt is over (failed, or retried later): release the claim.
            entry["lease_expires_at"] = None

        status_map[channel] = entry
        notification.delivery_status = status_map

        await self.session.flush()


def dispatch_lease_deadline() -> datetime:
    """When an in-flight ``sending`` claim may be retried."""
    return now_utc() + timedelta(seconds=DISPATCH_LEASE_SECONDS)
