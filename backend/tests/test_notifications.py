"""Tests for notification outbox writes + router read operations.

Phase 04: replaces legacy NotificationService tests. The new path:
- ``NotificationOutbox.enqueue`` writes rows with channel delivery_status
- Router endpoints handle list/mark-read directly via SQL
"""

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from courtpay.models.notification import Notification
from courtpay.models.tenant_member import TenantMember
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.services.notifications.service import NotificationService
from courtpay.shared.time import now_utc
from tests.support import link_member_account, reachable_channels


@pytest.mark.asyncio
async def test_enqueue_creates_row_for_each_channel(db_session):
    """enqueue writes a row with delivery_status entries for every channel."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    await link_member_account(
        db_session, tenant_id=tenant_id, member_id=member_id, name="M"
    )

    with reachable_channels():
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
            {
                "id": "approve",
                "label": "Approve",
                "url": "/api/x",
                "method": "POST",
                "variant": "primary",
            }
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
    stored = (
        await db_session.execute(
            select(Notification).where(Notification.id == notif.id)
        )
    ).scalar_one()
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
        tenant_id=tenant_id,
        member_id=member_id,
        type="t1",
        title="A",
        message=None,
        notif_metadata=None,
        channels=("in_app",),
    )
    n2 = await outbox.enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="t2",
        title="B",
        message=None,
        notif_metadata=None,
        channels=("in_app",),
    )
    n3 = await outbox.enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="t3",
        title="C",
        message=None,
        notif_metadata=None,
        channels=("in_app",),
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


@pytest.mark.asyncio
async def test_member_notification_list_filters_type_and_orders_newest_first(
    db_session,
):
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
    older = await outbox.enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="cash_out",
        title="Older",
        message=None,
        notif_metadata=None,
        channels=("in_app",),
    )
    other_type = await outbox.enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="payment",
        title="Other",
        message=None,
        notif_metadata=None,
        channels=("in_app",),
    )
    newer = await outbox.enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="cash_out",
        title="Newer",
        message=None,
        notif_metadata=None,
        channels=("in_app",),
    )
    other_type.created_at = now_utc()
    older.created_at = now_utc() - timedelta(minutes=2)
    newer.created_at = now_utc() - timedelta(minutes=1)
    await db_session.flush()

    rows, total = await NotificationService(db_session).list_for_member(
        member_id,
        tenant_id,
        unread_only=False,
        page=1,
        page_size=10,
        notification_type="cash_out",
    )

    assert total == 2
    assert [row.id for row in rows] == [newer.id, older.id]


@pytest.mark.asyncio
async def test_claim_pending_is_not_starved_by_terminal_rows(db_session):
    """100 terminal rows followed by 1 pending row: the pending row is claimed."""
    tenant_id = uuid.uuid4()
    outbox = NotificationOutbox(db_session)

    for _ in range(100):
        terminal = await outbox.enqueue(
            tenant_id=tenant_id,
            member_id=None,
            type="x",
            title="T",
            message="M",
            notif_metadata=None,
            channels=("in_app",),
        )
        await outbox.mark_status(terminal, "in_app", "sent")

    pending = await outbox.enqueue(
        tenant_id=tenant_id,
        member_id=None,
        type="x",
        title="T",
        message="M",
        notif_metadata=None,
        channels=("in_app",),
    )

    claimed = await outbox.claim_pending(limit=100)

    assert [n.id for n in claimed] == [pending.id]


@pytest.mark.asyncio
async def test_claim_pending_skips_channels_until_next_retry_is_due(db_session):
    """A pending channel whose backoff has not elapsed is not claimed."""
    tenant_id = uuid.uuid4()
    outbox = NotificationOutbox(db_session)
    notif = await outbox.enqueue(
        tenant_id=tenant_id,
        member_id=None,
        type="x",
        title="T",
        message="M",
        notif_metadata=None,
        channels=("in_app",),
    )

    status = dict(notif.delivery_status)
    entry = dict(status["in_app"])
    entry["next_retry_at"] = (now_utc() + timedelta(minutes=5)).isoformat()
    status["in_app"] = entry
    notif.delivery_status = status
    await db_session.flush()

    assert await outbox.claim_pending(limit=10) == []

    notif.delivery_status = {
        **status,
        "in_app": {
            **entry,
            "next_retry_at": (now_utc() - timedelta(seconds=1)).isoformat(),
        },
    }
    await db_session.flush()

    claimed = await outbox.claim_pending(limit=10)
    assert [n.id for n in claimed] == [notif.id]
