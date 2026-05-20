import asyncio
import logging
import uuid
from typing import List

from app.services.notifications.protocols import NotificationChannel

logger = logging.getLogger(__name__)


class CompositeNotificationChannel(NotificationChannel):
    """Composite notification channel that broadcasts notifications to multiple registered channels."""

    def __init__(self, channels: List[NotificationChannel]):
        self.channels = channels

    async def send(
        self,
        member_id: uuid.UUID,
        title: str,
        message: str,
        tenant_id: uuid.UUID,
        type: str,
        notif_metadata: dict | None = None,
    ) -> uuid.UUID | None:
        """Send notifications concurrently to all registered sub-channels."""
        tasks = [
            channel.send(member_id, title, message, tenant_id, type, notif_metadata)
            for channel in self.channels
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        db_id = None
        for i, res in enumerate(results):
            if isinstance(res, Exception):
                channel_name = self.channels[i].__class__.__name__
                logger.error(
                    f"Notification failed to deliver via channel {channel_name}: {res}",
                    exc_info=res,
                )
            elif isinstance(res, uuid.UUID):
                # Save the primary database notification ID from InAppChannel
                db_id = res

        return db_id
