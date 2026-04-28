import uuid
from datetime import datetime
import pytest
from sqlalchemy import select

from app.models.notification import Notification
from app.models.tenant_member import TenantMember
from app.services.notifications.in_app import InAppChannel
from app.services.notifications.service import NotificationService
from app.services.notifications.actions import NotificationAction, NotificationMetadata


@pytest.mark.asyncio
async def test_create_notification_with_actions(db_session):
    """Creating a notification with actions stores them in metadata."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="John",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)
    await db_session.commit()

    channel = InAppChannel(db_session)
    service = NotificationService(channel)

    actions = NotificationMetadata(actions=[
        NotificationAction(
            id="approve",
            label="Approve",
            url="/api/approve",
            method="POST",
            variant="primary"
        )
    ])

    notification = await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test_action",
        title="Action Test",
        message="Please approve this",
        notif_metadata=actions.to_dict()
    )

    # Verify return value
    assert notification.notif_metadata == actions.to_dict()
    assert notification.notif_metadata["actions"][0]["id"] == "approve"

    # Verify DB storage
    await db_session.flush()
    stmt = select(Notification).where(Notification.id == notification.id)
    result = await db_session.execute(stmt)
    stored = result.scalar_one()

    assert stored.notif_metadata == actions.to_dict()
    assert stored.notif_metadata["actions"][0]["label"] == "Approve"
