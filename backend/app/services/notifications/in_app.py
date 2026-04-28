import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification


class InAppChannel:
    """In-app notification channel that stores notifications in the database."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def send(
        self,
        member_id: uuid.UUID,
        title: str,
        message: str,
        tenant_id: uuid.UUID,
        type: str,
        notif_metadata: dict | None = None,
    ) -> uuid.UUID | None:
        """Store notification in database."""
        notification = Notification(
            tenant_id=tenant_id,
            member_id=member_id,
            type=type,
            title=title,
            message=message,
            notif_metadata=notif_metadata,
            is_read=False,
        )
        self.session.add(notification)
        await self.session.flush()
        return notification.id
