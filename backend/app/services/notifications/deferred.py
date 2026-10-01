"""DeferredChannel — wraps a slow notification channel and enqueues it to ARQ.

Design:
- A wrapper, NOT a NotificationChannel implementation (it does not satisfy the
  Protocol — its send() returns None, never raises). The composite treats it
  polymorphically via duck-typing.
- Constructor takes (channel_name, queue). channel_name is the registered ARQ
  job's discriminator (telegram | email). queue is a TaskQueue.
- send() serializes args (UUIDs to str) and enqueues send_notification_job.
- Enqueue failures are logged and swallowed — primary request must not break.
"""

from __future__ import annotations

import logging
import uuid

from app.tasks.queue import TaskQueue

logger = logging.getLogger(__name__)


class DeferredChannel:
    """ARQ-deferred proxy for a single slow notification channel."""

    def __init__(self, channel_name: str, queue: TaskQueue | None):
        if not channel_name:
            raise ValueError("channel_name is required")
        # queue is optional — workers and tests may construct services without one;
        # send() degrades gracefully (logs warning, drops the channel) in that case.
        self.channel_name = channel_name
        self.queue = queue

    async def send(
        self,
        member_id: uuid.UUID,
        title: str,
        message: str,
        tenant_id: uuid.UUID,
        type: str,
        notif_metadata: dict | None = None,
    ) -> None:
        """Enqueue a send_notification_job. Never raises.

        If no queue is available (worker or test context), log a warning and skip —
        the in-app channel still fires, slow channels are silently dropped.
        """
        if self.queue is None:
            logger.warning(
                "DeferredChannel[%s] dropping notification for member %s — no queue",
                self.channel_name,
                member_id,
            )
            return
        try:
            await self.queue.enqueue(
                "send_notification_job",
                self.channel_name,
                str(member_id),
                title,
                message,
                str(tenant_id),
                type,
                notif_metadata or {},
            )
        except Exception as exc:
            logger.error(
                "Failed to enqueue %s notification for member %s: %s",
                self.channel_name,
                member_id,
                exc,
                exc_info=True,
            )
