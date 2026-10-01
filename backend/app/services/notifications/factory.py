"""Notification channel factory.

Single source of truth for the standard composite channel layout used across
domain services (events, payments, settlements, transfers, cash_outs).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.notifications.composite import CompositeNotificationChannel
from app.services.notifications.deferred import DeferredChannel
from app.services.notifications.email import EmailChannel
from app.services.notifications.in_app import InAppChannel
from app.services.notifications.telegram import TelegramChannel
from app.tasks.queue import TaskQueue


def build_default_notification_channels(
    session: AsyncSession,
    queue: TaskQueue | None,
) -> CompositeNotificationChannel:
    """Standard composite: in-app inline (fast) + telegram & email deferred to ARQ.

    Use this at every router-facing dispatch site. Adding a new slow channel =
    one entry here, zero call-site changes.

    `queue` may be None — the deferred channels log a warning and drop the
    notification; in-app still fires. Useful for worker contexts and tests
    that don't have a broker.
    """
    return CompositeNotificationChannel(
        [
            InAppChannel(session),
            DeferredChannel("telegram", queue),
            DeferredChannel("email", queue),
        ]
    )


def build_inline_only(session: AsyncSession) -> CompositeNotificationChannel:
    """In-app only. For tests / callers that want only the fast DB-write path."""
    return CompositeNotificationChannel([InAppChannel(session)])


def build_worker_channels(session: AsyncSession) -> CompositeNotificationChannel:
    """All three channels inline. For worker contexts that ARE the async background.

    The cash-out bill worker uses this — it IS already in an async background
    context. Re-enqueueing telegram/email would loop; sending them inline here
    completes the deferred delivery at the worker boundary.
    """
    return CompositeNotificationChannel(
        [
            InAppChannel(session),
            TelegramChannel(session),
            EmailChannel(session),
        ]
    )
