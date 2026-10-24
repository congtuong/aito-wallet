"""Tests for NotificationOutbox — transactional outbox writer + claim/mark.

Phase 01 of the notification outbox rewrite. Replaces composite/deferred
fan-out with a single row insert + per-channel JSONB status that the worker
drains in Phase 03.
"""

import uuid
from datetime import datetime

import pytest
from sqlalchemy import select

from courtpay.models.notification import Notification
from courtpay.models.tenant_member import TenantMember
from courtpay.services.notifications.outbox import NotificationOutbox


@pytest.mark.asyncio
async def test_enqueue_inserts_notification_row_with_all_channels_pending(db_session):
    """enqueue creates a Notification row with delivery_status=pending for every channel."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id, tenant_id=tenant_id, name="M", balance=0, joined_at=datetime.now()
    )
    db_session.add(member)
    await db_session.flush()

    notif = await NotificationOutbox(db_session).enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="cash_out_closed",
        title="T",
        message="M",
        notif_metadata={"k": "v"},
        channels=("in_app", "telegram", "email"),
    )

    assert notif.id is not None
    assert notif.tenant_id == tenant_id
    assert notif.member_id == member_id
    assert notif.is_read is False
    assert notif.delivery_status == {
        "in_app":   {"status": "pending", "attempts": 0, "next_retry_at": None, "delivered_at": None, "last_error": None},
        "telegram": {"status": "pending", "attempts": 0, "next_retry_at": None, "delivered_at": None, "last_error": None},
        "email":    {"status": "pending", "attempts": 0, "next_retry_at": None, "delivered_at": None, "last_error": None},
    }

    stmt = select(Notification).where(Notification.id == notif.id)
    stored = (await db_session.execute(stmt)).scalar_one()
    assert stored.delivery_status["in_app"]["status"] == "pending"


@pytest.mark.asyncio
async def test_enqueue_with_single_channel(db_session):
    """enqueue honors the channels iterable — only listed channels get pending entries."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id, tenant_id=tenant_id, name="M", balance=0, joined_at=datetime.now()
    )
    db_session.add(member)
    await db_session.flush()

    notif = await NotificationOutbox(db_session).enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="test",
        title="T",
        message="M",
        notif_metadata=None,
        channels=("in_app",),
    )

    assert list(notif.delivery_status.keys()) == ["in_app"]
    assert notif.delivery_status["in_app"]["status"] == "pending"


@pytest.mark.asyncio
async def test_claim_pending_returns_pending_rows(db_session):
    """claim_pending returns rows with at least one pending channel."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id, tenant_id=tenant_id, name="M", balance=0, joined_at=datetime.now()
    )
    db_session.add(member)
    await db_session.flush()

    outbox = NotificationOutbox(db_session)
    pending = await outbox.enqueue(
        tenant_id=tenant_id, member_id=member_id, type="x", title="T", message="M",
        notif_metadata=None, channels=("in_app",),
    )
    sent = await outbox.enqueue(
        tenant_id=tenant_id, member_id=member_id, type="x", title="T", message="M",
        notif_metadata=None, channels=("in_app",),
    )
    await outbox.mark_status(sent, "in_app", "sent")

    claimed = await outbox.claim_pending(limit=10)
    claimed_ids = {n.id for n in claimed}
    assert pending.id in claimed_ids
    assert sent.id not in claimed_ids


@pytest.mark.asyncio
async def test_mark_status_updates_delivery_status_jsonb(db_session):
    """mark_status rewrites the JSONB path for one channel, leaves others alone."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id, tenant_id=tenant_id, name="M", balance=0, joined_at=datetime.now()
    )
    db_session.add(member)
    await db_session.flush()

    outbox = NotificationOutbox(db_session)
    notif = await outbox.enqueue(
        tenant_id=tenant_id, member_id=member_id, type="x", title="T", message="M",
        notif_metadata=None, channels=("in_app", "telegram", "email"),
    )

    await outbox.mark_status(notif, "in_app", "sent")
    await db_session.refresh(notif)
    assert notif.delivery_status["in_app"]["status"] == "sent"
    assert notif.delivery_status["in_app"]["delivered_at"] is not None
    assert notif.delivery_status["telegram"]["status"] == "pending"
    assert notif.delivery_status["email"]["status"] == "pending"


@pytest.mark.asyncio
async def test_mark_status_records_error_on_failure(db_session):
    """mark_status with error= stores last_error + increments attempts."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    member = TenantMember(
        id=member_id, tenant_id=tenant_id, name="M", balance=0, joined_at=datetime.now()
    )
    db_session.add(member)
    await db_session.flush()

    outbox = NotificationOutbox(db_session)
    notif = await outbox.enqueue(
        tenant_id=tenant_id, member_id=member_id, type="x", title="T", message="M",
        notif_metadata=None, channels=("telegram",),
    )

    await outbox.mark_status(notif, "telegram", "pending", error="smtp timeout")
    await db_session.refresh(notif)
    assert notif.delivery_status["telegram"]["status"] == "pending"
    assert notif.delivery_status["telegram"]["last_error"] == "smtp timeout"
    assert notif.delivery_status["telegram"]["attempts"] == 1


@pytest.mark.asyncio
async def test_default_delivery_status_is_empty_jsonb(db_session):
    """Notifications created without outbox.enqueue still default delivery_status={}."""
    tenant_id = uuid.uuid4()
    notif = Notification(
        tenant_id=tenant_id, member_id=None, type="legacy", title="L", message=None
    )
    db_session.add(notif)
    await db_session.flush()
    assert notif.delivery_status == {}
