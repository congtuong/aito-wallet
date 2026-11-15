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
from tests.support import link_member_account, reachable_channels


@pytest.mark.asyncio
async def test_enqueue_inserts_notification_row_with_all_channels_pending(db_session):
    """enqueue creates a Notification row with delivery_status=pending for every channel."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    await link_member_account(
        db_session, tenant_id=tenant_id, member_id=member_id, name="M"
    )

    with reachable_channels():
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
    fresh = {
        "status": "pending",
        "attempts": 0,
        "next_retry_at": None,
        "claim_id": None,
        "lease_expires_at": None,
        "delivered_at": None,
        "last_error": None,
    }
    assert notif.delivery_status == {
        "in_app": dict(fresh),
        "telegram": dict(fresh),
        "email": dict(fresh),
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
        tenant_id=tenant_id,
        member_id=member_id,
        type="x",
        title="T",
        message="M",
        notif_metadata=None,
        channels=("in_app",),
    )
    sent = await outbox.enqueue(
        tenant_id=tenant_id,
        member_id=member_id,
        type="x",
        title="T",
        message="M",
        notif_metadata=None,
        channels=("in_app",),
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
    await link_member_account(
        db_session, tenant_id=tenant_id, member_id=member_id, name="M"
    )

    outbox = NotificationOutbox(db_session)
    with reachable_channels():
        notif = await outbox.enqueue(
            tenant_id=tenant_id,
            member_id=member_id,
            type="x",
            title="T",
            message="M",
            notif_metadata=None,
            channels=("in_app", "telegram", "email"),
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
    await link_member_account(
        db_session, tenant_id=tenant_id, member_id=member_id, name="M"
    )

    outbox = NotificationOutbox(db_session)
    with reachable_channels(email=False):
        notif = await outbox.enqueue(
            tenant_id=tenant_id,
            member_id=member_id,
            type="x",
            title="T",
            message="M",
            notif_metadata=None,
            channels=("telegram",),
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


# --- claim fencing -----------------------------------------------------------


async def _row_with_two_channels(db_session) -> Notification:
    notif = await NotificationOutbox(db_session).enqueue(
        tenant_id=uuid.uuid4(),
        member_id=None,
        type="x",
        title="T",
        message="M",
        notif_metadata=None,
        channels=("telegram", "email"),
    )
    await db_session.commit()
    return notif


@pytest.mark.asyncio
async def test_finalize_keeps_a_concurrent_channel_claim(db_session):
    """Finishing telegram must not reset email's in-flight claim.

    Email's backoff can expire while telegram is still being sent; a second
    worker then claims email on the same row. Writing the old in-memory map
    would put email back to pending and send it twice.
    """
    outbox = NotificationOutbox(db_session)
    notif = await _row_with_two_channels(db_session)

    telegram_claim = await outbox.begin_dispatch(notif, "telegram")
    await db_session.commit()
    email_claim = await outbox.begin_dispatch(notif, "email")
    await db_session.commit()

    wrote = await outbox.finalize(
        notif.id,
        "telegram",
        telegram_claim,
        lambda entry: {
            **entry,
            "status": "sent",
            "claim_id": None,
            "lease_expires_at": None,
        },
    )

    assert wrote is True
    await db_session.refresh(notif)
    assert notif.delivery_status["telegram"]["status"] == "sent"
    assert notif.delivery_status["email"]["status"] == "sending"
    assert notif.delivery_status["email"]["claim_id"] == email_claim


@pytest.mark.asyncio
async def test_finalize_drops_a_claim_reassigned_after_lease_expiry(db_session):
    """A late completion from the previous claim owner is ignored, not merged."""
    outbox = NotificationOutbox(db_session)
    notif = await _row_with_two_channels(db_session)

    stale_claim = await outbox.begin_dispatch(notif, "telegram")
    await db_session.commit()
    # Lease expired, a second worker claimed the same channel.
    current_claim = await outbox.begin_dispatch(notif, "telegram")
    await db_session.commit()

    wrote = await outbox.finalize(
        notif.id,
        "telegram",
        stale_claim,
        lambda entry: {**entry, "status": "sent", "claim_id": None},
    )

    assert wrote is False
    await db_session.refresh(notif)
    entry = notif.delivery_status["telegram"]
    assert entry["status"] == "sending"
    assert entry["claim_id"] == current_claim
