import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.notification import Notification
from app.models.tenant_member import TenantMember
from app.services.notifications.in_app import InAppChannel
from app.services.notifications.service import NotificationService


@pytest.mark.asyncio
async def test_create_notification(db_session):
    """Creating a notification stores it in the database."""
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
    await db_session.flush()

    channel = InAppChannel(db_session)
    service = NotificationService(channel)

    notification = await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="payment_received",
        title="Payment received",
        message="You received 500,000 VND",
    )

    assert notification.id is not None
    assert notification.tenant_id == tenant_id
    assert notification.member_id == member_id
    assert notification.type == "payment_received"
    assert notification.title == "Payment received"
    assert notification.message == "You received 500,000 VND"
    assert notification.is_read is False


@pytest.mark.asyncio
async def test_mark_notification_read(db_session):
    """Marking a notification as read updates the is_read field."""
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
    await db_session.flush()

    channel = InAppChannel(db_session)
    service = NotificationService(channel)

    notification = await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test",
        title="Test",
        message="Test message",
    )

    assert notification.is_read is False

    await service.mark_read(notification.id, member_id)

    await db_session.refresh(notification)
    assert notification.is_read is True


@pytest.mark.asyncio
async def test_mark_all_read(db_session):
    """Marking all notifications as read for a member."""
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
    await db_session.flush()

    channel = InAppChannel(db_session)
    service = NotificationService(channel)

    # Create multiple notifications
    await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test1",
        title="Test 1",
        message="Message 1",
    )
    await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test2",
        title="Test 2",
        message="Message 2",
    )
    await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test3",
        title="Test 3",
        message="Message 3",
    )

    # Mark all as read
    await service.mark_all_read(tenant_id, member_id)

    # Verify all are read
    unread = await service.list_unread(tenant_id, member_id)
    assert len(unread) == 0


@pytest.mark.asyncio
async def test_list_unread_notifications(db_session):
    """Listing unread notifications returns only unread ones."""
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
    await db_session.flush()

    channel = InAppChannel(db_session)
    service = NotificationService(channel)

    # Create 3 unread notifications
    n1 = await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test1",
        title="Test 1",
        message="Message 1",
    )
    n2 = await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test2",
        title="Test 2",
        message="Message 2",
    )
    n3 = await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test3",
        title="Test 3",
        message="Message 3",
    )

    # Mark one as read
    await service.mark_read(n2.id, member_id)

    # List unread
    unread = await service.list_unread(tenant_id, member_id)
    assert len(unread) == 2
    unread_ids = {n.id for n in unread}
    assert n1.id in unread_ids
    assert n3.id in unread_ids
    assert n2.id not in unread_ids


@pytest.mark.asyncio
async def test_list_notifications_includes_read_entries_when_requested(db_session):
    """Listing all notifications should include both read and unread entries."""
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
    await db_session.flush()

    channel = InAppChannel(db_session)
    service = NotificationService(channel)

    read_notification = await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test1",
        title="Read",
        message="Already read",
    )
    unread_notification = await service.create(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test2",
        title="Unread",
        message="Still unread",
    )
    await service.mark_read(read_notification.id, member_id)

    notifications, total = await service.list_notifications(tenant_id, member_id)

    assert len(notifications) == 2
    assert total == 2
    notification_ids = {notification.id for notification in notifications}
    assert read_notification.id in notification_ids
    assert unread_notification.id in notification_ids


@pytest.mark.asyncio
async def test_in_app_channel_send(db_session):
    """InAppChannel.send stores notification in database."""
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
    await db_session.flush()

    channel = InAppChannel(db_session)
    await channel.send(
        member_id=member_id,
        tenant_id=tenant_id,
        title="Test notification",
        message="Test message",
        type="test",
    )

    # Verify it was stored
    from sqlalchemy import select
    stmt = select(Notification).where(Notification.member_id == member_id)
    result = await db_session.execute(stmt)
    notifications = list(result.scalars().all())

    assert len(notifications) == 1
    assert notifications[0].title == "Test notification"
    assert notifications[0].message == "Test message"
    assert notifications[0].type == "test"
