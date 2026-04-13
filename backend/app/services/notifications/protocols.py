import uuid
from typing import Protocol, runtime_checkable


@runtime_checkable
class NotificationChannel(Protocol):
    """Protocol for notification delivery channels."""

    async def send(
        self,
        member_id: uuid.UUID,
        title: str,
        message: str,
        tenant_id: uuid.UUID,
        type: str,
    ) -> uuid.UUID | None:
        """Send a notification to a member.

        Returns:
            Notification UUID if stored, None otherwise
        """
        ...
