"""Tests for notification outbox writes + router read operations.

Phase 04: replaces legacy NotificationService tests. The new path:
- ``NotificationOutbox.enqueue`` writes rows with channel delivery_status
- Router endpoints handle list/mark-read directly via SQL
"""

import uuid
from datetime import datetime

import pytest
from sqlalchemy import select

from courtpay.models.notification import Notification
from courtpay.models.tenant_member import TenantMember
from courtpay.services.notifications.outbox import NotificationOutbox


@pytest.mark.asyncio
async def test_enqueue_creates_row_for_each_channel(db_session):
    """enqueue writes a row with delivery_status entries for every channel."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="M",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)
    await db_session.flush()

    notif = await NotificationOutbox(db_session).enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="payment_received",
        title="Payment received",
        message="You received 500,000 VND",
        notif_metadata=None,
        channels=("in_app", "telegram", "email"),
    )

    assert notif.id is not None
    assert notif.tenant_id == tenant_id
    assert notif.member_id == member_id
    assert notif.is_read is False
    assert set(notif.delivery_status.keys()) == {"in_app", "telegram", "email"}
    for entry in notif.delivery_status.values():
        assert entry["status"] == "pending"
        assert entry["attempts"] == 0


@pytest.mark.asyncio
async def test_enqueue_persists_metadata(db_session):
    """NotificationAction metadata round-trips through the outbox writer."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="M",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)
    await db_session.flush()

    actions_dict = {
        "actions": [
            {"id": "approve", "label": "Approve", "url": "/api/x", "method": "POST", "variant": "primary"}
        ]
    }
    notif = await NotificationOutbox(db_session).enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test_action",
        title="Action Test",
        message="Please approve",
        notif_metadata=actions_dict,
        channels=("in_app",),
    )

    assert notif.notif_metadata == actions_dict
    stored = (await db_session.execute(
        select(Notification).where(Notification.id == notif.id)
    )).scalar_one()
    assert stored.notif_metadata["actions"][0]["id"] == "approve"


@pytest.mark.asyncio
async def test_mark_status_updates_delivery_status(db_session):
    """mark_status updates JSONB; downstream mark_read flips is_read."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="M",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)
    await db_session.flush()

    outbox = NotificationOutbox(db_session)
    notif = await outbox.enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="x",
        title="T",
        message="M",
        notif_metadata=None,
        channels=("in_app",),
    )
    await outbox.mark_status(notif, "in_app", "sent")

    notif.is_read = True
    await db_session.flush()

    await db_session.refresh(notif)
    assert notif.is_read is True
    assert notif.delivery_status["in_app"]["status"] == "sent"


@pytest.mark.asyncio
async def test_list_unread_filters(db_session):
    """Router query: list_unread returns rows where is_read=False."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="M",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)
    await db_session.flush()

    outbox = NotificationOutbox(db_session)
    n1 = await outbox.enqueue(
        tenant_id=tenant_id, member_id=member_id, type="t1", title="A", message=None,
        notif_metadata=None, channels=("in_app",),
    )
    n2 = await outbox.enqueue(
        tenant_id=tenant_id, member_id=member_id, type="t2", title="B", message=None,
        notif_metadata=None, channels=("in_app",),
    )
    n3 = await outbox.enqueue(
        tenant_id=tenant_id, member_id=member_id, type="t3", title="C", message=None,
        notif_metadata=None, channels=("in_app",),
    )

    n2.is_read = True
    await db_session.flush()

    stmt = select(Notification).where(
        Notification.tenant_id == tenant_id,
        Notification.member_id == member_id,
        Notification.is_read.is_(False),
    )
    rows = list((await db_session.execute(stmt)).scalars().all())
    ids = {n.id for n in rows}
    assert n1.id in ids
    assert n2.id not in ids
    assert n3.id in ids
