"""Notification outbox — transactional writer + claim/mark for worker drain.

Replaces the channel-strategy + composite/deferred fan-out. Domain code calls
``enqueue`` inside the same transaction as the business event; the row carries
per-channel ``delivery_status`` JSONB; a worker (Phase 03) claims pending
deliveries via ``FOR UPDATE SKIP LOCKED`` and dispatches them in parallel.

Per-channel entry shape::

    {"status": "pending|sent|failed|dead_letter",
     "attempts": int,
     "next_retry_at": iso8601 | None,
     "delivered_at": iso8601 | None,
     "last_error": str | None}
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification


CHANNELS = ("in_app", "telegram", "email")
PENDING = "pending"
SENT = "sent"
FAILED = "failed"
DEAD_LETTER = "dead_letter"


def _empty_entry() -> dict:
    """Default entry for a freshly-enqueued channel."""
    return {
        "status": PENDING,
        "attempts": 0,
        "next_retry_at": None,
        "delivered_at": None,
        "last_error": None,
    }


class NotificationOutbox:
    """Outbox writer for the notifications table.

    Call ``enqueue`` inside the same transaction as the domain event that
    triggers the notification. The worker calls ``claim_pending`` and
    ``mark_status``.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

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
        """Insert a Notification row with every channel marked pending."""
        delivery_status = {ch: _empty_entry() for ch in channels}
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
        return notif

    async def claim_pending(self, *, limit: int = 100) -> list[Notification]:
        """Return up to ``limit`` rows with at least one pending/failed channel.

        Uses ``FOR UPDATE SKIP LOCKED`` so multiple workers can drain in
        parallel without blocking each other.
        """
        stmt = (
            select(Notification)
            .where(Notification.delivery_status != {})
            .order_by(Notification.created_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        result = await self.session.execute(stmt)
        rows = list(result.scalars().all())
        # Filter Python-side: row has at least one pending/failed entry.
        return [
            r
            for r in rows
            if any(
                isinstance(r.delivery_status.get(ch), dict)
                and r.delivery_status[ch].get("status") in (PENDING, FAILED)
                for ch in r.delivery_status
            )
        ]

    async def mark_status(
        self,
        notification: Notification,
        channel: str,
        status: str,
        *,
        error: str | None = None,
    ) -> None:
        """Update the JSONB entry for one channel on one notification.

        ``status`` should be one of ``pending``, ``sent``, ``failed``,
        ``dead_letter``. ``error`` records ``last_error`` and bumps
        ``attempts``.
        """
        # Reassign to trigger SQLAlchemy JSONB change detection on the
        # plain dict (no MutableDict.as_mutable wrapper used).
        status_map = dict(notification.delivery_status)
        entry = dict(status_map.get(channel) or _empty_entry())

        entry["status"] = status
        if error is not None:
            entry["last_error"] = error
            entry["attempts"] = int(entry.get("attempts", 0)) + 1
        if status == SENT:
            entry["delivered_at"] = datetime.now(timezone.utc).isoformat()
            entry["last_error"] = None

        status_map[channel] = entry
        notification.delivery_status = status_map

        await self.session.flush()
