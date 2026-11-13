"""Action links: one row per button, deterministic token, one-shot use."""

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from courtpay.models.notification_action_token import NotificationActionToken
from courtpay.models.tenant_member import TenantMember
from courtpay.services.notifications.actions import store, tokens
from courtpay.services.notifications.actions.digest import digest_for
from courtpay.services.notifications.dispatchers import (
    ACTION_NOTE,
    EmailDispatcher,
    NotificationContent,
    _inline_buttons,
)
from courtpay.services.notifications.outbox import NotificationOutbox


async def _member(db, tenant_id, name="Member"):
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name=name,
        role="member",
        balance=0,
        joined_at=datetime.now(),
    )
    db.add(member)
    await db.flush()
    return member


async def _enqueue(db, *, type_, member, metadata, tenant_id):
    return await NotificationOutbox(db).enqueue(
        tenant_id=tenant_id,
        member_id=member.id,
        type=type_,
        title="T",
        message="M",
        notif_metadata=metadata,
        channels=("in_app",),
    )


@pytest.mark.asyncio
async def test_mints_one_row_per_action_and_never_stores_the_token(db_session):
    tenant_id = uuid.uuid4()
    member = await _member(db_session, tenant_id)
    cash_out_id = uuid.uuid4()
    db_session.add(
        __import__("courtpay.models.cash_out", fromlist=["CashOut"]).CashOut(
            id=cash_out_id,
            tenant_id=tenant_id,
            created_by=member.id,
            paid_by=member.id,
            title="Bill",
            category="court",
            total_amount=1000,
            discount_amount=0,
            status="pending_approval",
        )
    )
    await db_session.flush()

    notification = await _enqueue(
        db_session,
        type_="cash_out_approval",
        member=member,
        metadata={"cash_out_id": str(cash_out_id)},
        tenant_id=tenant_id,
    )

    rows = list(
        (
            await db_session.execute(
                select(NotificationActionToken).where(
                    NotificationActionToken.notification_id == notification.id
                )
            )
        )
        .scalars()
        .all()
    )
    assert {row.action for row in rows} == {"approve", "reject"}
    assert "token" not in notification.notif_metadata
    assert all(
        row.target_type == "cash_out" and row.target_id == cash_out_id
        for row in rows
    )
    assert all(row.expires_at - datetime.now() <= timedelta(days=30, minutes=1) for row in rows)


@pytest.mark.asyncio
async def test_token_roundtrip_and_tampering(db_session):
    tenant_id = uuid.uuid4()
    member = await _member(db_session, tenant_id)
    cash_out_id = uuid.uuid4()
    from courtpay.models.cash_out import CashOut

    db_session.add(
        CashOut(
            id=cash_out_id, tenant_id=tenant_id, created_by=member.id,
            paid_by=member.id, title="Bill", category="court",
            total_amount=1000, discount_amount=0, status="pending_approval",
        )
    )
    await db_session.flush()
    notification = await _enqueue(
        db_session,
        type_="cash_out_approval",
        member=member,
        metadata={"cash_out_id": str(cash_out_id)},
        tenant_id=tenant_id,
    )
    row = (
        await db_session.execute(
            select(NotificationActionToken).where(
                NotificationActionToken.notification_id == notification.id,
                NotificationActionToken.action == "approve",
            )
        )
    ).scalar_one()

    token = tokens.encode(row)
    resolved = await store.resolve(db_session, token)
    assert resolved is not None and resolved.id == row.id

    assert await store.resolve(db_session, token[:-2] + "XX") is None
    assert await store.resolve(db_session, "not-a-token") is None


@pytest.mark.asyncio
async def test_digest_changes_when_terms_change(db_session):
    tenant_id = uuid.uuid4()
    member = await _member(db_session, tenant_id)
    from courtpay.models.cash_out import CashOut

    cash_out = CashOut(
        id=uuid.uuid4(), tenant_id=tenant_id, created_by=member.id,
        paid_by=member.id, title="Bill", category="court",
        total_amount=1000, discount_amount=0, status="pending_approval",
    )
    db_session.add(cash_out)
    await db_session.flush()

    before = await digest_for(db_session, "cash_out", cash_out.id)
    cash_out.total_amount = 2000
    await db_session.flush()
    after = await digest_for(db_session, "cash_out", cash_out.id)

    assert before and after and before != after


def test_email_and_telegram_render_the_buttons_and_the_30_day_note():
    links = [("Xác nhận", "primary", "https://app.test/act/abc")]
    notification = __import__(
        "courtpay.models.notification", fromlist=["Notification"]
    ).Notification
    notif = notification(
        tenant_id=uuid.uuid4(), member_id=uuid.uuid4(), type="cash_out_approval",
        title="T", message="M", notif_metadata={}, is_read=False,
        delivery_status={},
    )
    content = NotificationContent.from_notification(notif, deep_link="")

    html = EmailDispatcher._render_html("An", content, links)
    plain = EmailDispatcher._render_plain("An", content, links)
    assert "https://app.test/act/abc" in html
    assert "https://app.test/act/abc" in plain
    assert ACTION_NOTE in plain

    markup = _inline_buttons(links)
    assert markup == {"inline_keyboard": [[{"text": "Xác nhận", "url": links[0][2]}]]}


@pytest.mark.asyncio
async def test_minting_for_one_voter_does_not_revoke_another(db_session):
    """Each voter gets their own live links for the same cash-out."""
    tenant_id = uuid.uuid4()
    payer = await _member(db_session, tenant_id, "Payer")
    debtor = await _member(db_session, tenant_id, "Debtor")
    cash_out_id = uuid.uuid4()
    from courtpay.models.cash_out import CashOut

    db_session.add(
        CashOut(
            id=cash_out_id, tenant_id=tenant_id, created_by=payer.id,
            paid_by=payer.id, title="Bill", category="court",
            total_amount=1000, discount_amount=0, status="pending_approval",
        )
    )
    await db_session.flush()

    await _enqueue(
        db_session, type_="cash_out_approval", member=payer,
        metadata={"cash_out_id": str(cash_out_id)}, tenant_id=tenant_id,
    )
    await _enqueue(
        db_session, type_="cash_out_approval", member=debtor,
        metadata={"cash_out_id": str(cash_out_id)}, tenant_id=tenant_id,
    )

    rows = list(
        (
            await db_session.execute(
                select(NotificationActionToken).where(
                    NotificationActionToken.target_id == cash_out_id
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(rows) == 4
    assert all(row.revoked_at is None for row in rows)


@pytest.mark.asyncio
async def test_without_the_secret_no_buttons_are_minted(db_session, monkeypatch):
    """A deployment that has not set ACTION_TOKEN_SECRET still boots cleanly."""
    from courtpay.services.notifications.actions import store as action_store

    tenant_id = uuid.uuid4()
    member = await _member(db_session, tenant_id)
    cash_out_id = uuid.uuid4()
    from courtpay.models.cash_out import CashOut

    db_session.add(
        CashOut(
            id=cash_out_id, tenant_id=tenant_id, created_by=member.id,
            paid_by=member.id, title="Bill", category="court",
            total_amount=1000, discount_amount=0, status="pending_approval",
        )
    )
    await db_session.flush()

    from courtpay.services.notifications.actions import tokens as token_codec

    monkeypatch.setattr(token_codec.settings, "ACTION_TOKEN_SECRET", None, raising=False)

    notification = await _enqueue(
        db_session, type_="cash_out_approval", member=member,
        metadata={"cash_out_id": str(cash_out_id)}, tenant_id=tenant_id,
    )

    rows = list(
        (
            await db_session.execute(
                select(NotificationActionToken).where(
                    NotificationActionToken.notification_id == notification.id
                )
            )
        )
        .scalars()
        .all()
    )
    assert rows == []
    assert await action_store.link_rows(db_session, notification) == []
