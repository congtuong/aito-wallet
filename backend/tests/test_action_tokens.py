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
        row.target_type == "cash_out" and row.target_id == cash_out_id for row in rows
    )
    assert all(
        row.expires_at - datetime.now() <= timedelta(days=30, minutes=1) for row in rows
    )


@pytest.mark.asyncio
async def test_token_roundtrip_and_tampering(db_session):
    tenant_id = uuid.uuid4()
    member = await _member(db_session, tenant_id)
    cash_out_id = uuid.uuid4()
    from courtpay.models.cash_out import CashOut

    db_session.add(
        CashOut(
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
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=member.id,
        paid_by=member.id,
        title="Bill",
        category="court",
        total_amount=1000,
        discount_amount=0,
        status="pending_approval",
    )
    db_session.add(cash_out)
    await db_session.flush()

    before = await digest_for(db_session, "cash_out", cash_out.id)
    cash_out.total_amount = 2000
    await db_session.flush()
    after = await digest_for(db_session, "cash_out", cash_out.id)

    assert before and after and before != after


def test_email_and_telegram_render_the_buttons_and_the_30_day_note():
    links = [
        (
            "Xác nhận",
            "primary",
            "https://app.test/act/abc",
            "Chỉ xác nhận hóa đơn là có thật.",
        )
    ]
    notification = __import__(
        "courtpay.models.notification", fromlist=["Notification"]
    ).Notification
    notif = notification(
        tenant_id=uuid.uuid4(),
        member_id=uuid.uuid4(),
        type="cash_out_approval",
        title="T",
        message="M",
        notif_metadata={},
        is_read=False,
        delivery_status={},
    )
    content = NotificationContent.from_notification(notif, deep_link="")

    html = EmailDispatcher._render_html("An", content, links)
    plain = EmailDispatcher._render_plain("An", content, links)
    assert "https://app.test/act/abc" in html
    assert "https://app.test/act/abc" in plain
    assert '<div style="text-align:center;margin:0 0 10px">' in html
    assert ACTION_NOTE in plain
    assert "Chỉ xác nhận hóa đơn là có thật." in html
    assert "Chỉ xác nhận hóa đơn là có thật." in plain

    message = EmailDispatcher._build_message("an@example.com", "An", content, links)
    html_part = next(
        part for part in message.walk() if part.get_content_type() == "text/html"
    )
    assert f"cid:courtpay-logo" in html_part.get_content()
    assert any(part.get("Content-ID") == "<courtpay-logo>" for part in message.walk())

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
            id=cash_out_id,
            tenant_id=tenant_id,
            created_by=payer.id,
            paid_by=payer.id,
            title="Bill",
            category="court",
            total_amount=1000,
            discount_amount=0,
            status="pending_approval",
        )
    )
    await db_session.flush()

    await _enqueue(
        db_session,
        type_="cash_out_approval",
        member=payer,
        metadata={"cash_out_id": str(cash_out_id)},
        tenant_id=tenant_id,
    )
    await _enqueue(
        db_session,
        type_="cash_out_approval",
        member=debtor,
        metadata={"cash_out_id": str(cash_out_id)},
        tenant_id=tenant_id,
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

    from courtpay.services.notifications.actions import tokens as token_codec

    monkeypatch.setattr(
        token_codec.settings, "ACTION_TOKEN_SECRET", None, raising=False
    )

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
    assert rows == []
    assert await action_store.link_rows(db_session, notification) == []


def test_topup_review_uses_topup_copy_not_debt_copy():
    """The same transfer_approval type carries a top-up; the copy must differ."""
    from courtpay.services.notifications.actions.specs import description_for

    assert "khoản nộp" in description_for(
        "transfer_approval", "approve", {"transfer_kind": "topup"}
    )
    assert "khoản nợ" in description_for("transfer_approval", "approve", {}).lower()
    assert "khoản nộp" in description_for(
        "transfer_approval", "reject", {"transfer_kind": "topup"}
    )


@pytest.mark.asyncio
async def test_topup_review_notifies_staff_and_not_the_payer_with_buttons(db_session):
    """Staff get actionable buttons; the payer gets an informational row."""
    from courtpay.models.notification import Notification
    from courtpay.models.tenant import Tenant
    from courtpay.models.user import User
    from courtpay.services.notifications.dispatchers import NotificationContent
    from courtpay.services.payments.sepay import SePayParser
    from courtpay.services.payments.service import PaymentService
    from courtpay.services.transfers.service import TransferService

    tenant = Tenant(name="T", invite_code=f"topup-{uuid.uuid4().hex[:8]}")
    db_session.add(tenant)
    await db_session.flush()
    payer = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Payer", balance=0, role="member"
    )
    admin_user = User(
        id=uuid.uuid4(),
        email=f"admin-{uuid.uuid4().hex[:8]}@example.test",
        password_hash="x",
        name="Admin",
    )
    admin = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=admin_user.id,
        name="Admin",
        balance=0,
        role="admin",
    )
    db_session.add_all([payer, admin_user, admin])
    await db_session.flush()

    transfer = await TransferService(db_session).create(
        tenant_id=tenant.id,
        cash_out_id=None,
        from_id=None,
        to_id=payer.id,
        amount=100_000,
        created_by=payer.id,
        status="pending",
    )
    await PaymentService(db_session, SePayParser()).request_review(
        tenant.id, transfer.id, payer.id
    )

    payer_notification = (
        await db_session.execute(
            select(Notification).where(
                Notification.type == "transfer_topup_submitted",
                Notification.member_id == payer.id,
            )
        )
    ).scalar_one()
    staff_notification = (
        await db_session.execute(
            select(Notification).where(
                Notification.type == "transfer_approval",
                Notification.member_id == admin.id,
            )
        )
    ).scalar_one()

    # The payer is informed, not asked to press a button they cannot use.
    assert not (payer_notification.notif_metadata or {}).get("actions")
    assert await store.link_rows(db_session, payer_notification) == []
    payer_content = NotificationContent.from_notification(payer_notification)
    assert payer_content.counterparty is None
    assert payer_content.cta_label == "Mở CourtPay để xem"
    assert "quản trị viên" in " ".join(payer_content.notes())

    # Staff get the decision links, and the copy addresses them as the actor.
    assert (staff_notification.notif_metadata or {}).get("actions")
    assert len(await store.link_rows(db_session, staff_notification)) == 2
    staff_content = NotificationContent.from_notification(staff_notification)
    assert staff_content.can_decide is True
    assert staff_content.cta_label == "Mở CourtPay để xác nhận"
    assert "chờ bạn xác nhận" in " ".join(staff_content.notes())
    assert "Payer" in staff_notification.message
    assert (staff_notification.notif_metadata or {})["depositor_name"] == "Payer"
    assert staff_content.counterparty == "Payer"
    assert ("Người nộp", "Payer") in staff_content.detail_pairs()

    token_row = (
        await db_session.execute(
            select(NotificationActionToken)
            .where(NotificationActionToken.notification_id == staff_notification.id)
            .limit(1)
        )
    ).scalar_one()
    from courtpay.services.notifications.actions.routes import _notification_summary

    summary = await _notification_summary(db_session, token_row)
    assert summary["depositor_name"] == "Payer"

    rows = await store.link_rows(db_session, staff_notification)
    approve = next(row for row in rows if row[1] == "Đã nhận tiền")
    from courtpay.services.notifications.actions import executor

    result = await executor.execute(db_session, approve[3])
    await db_session.commit()
    assert result["target_status"] == "completed"
    await db_session.refresh(transfer)
    await db_session.refresh(payer)
    assert transfer.status == "completed"
    assert payer.balance == 100_000


def test_telegram_guide_escapes_labels_and_descriptions():
    from courtpay.services.notifications.dispatchers import _telegram_action_guide

    guide = _telegram_action_guide(
        [
            (
                "Xác nhận",
                "primary",
                "https://app.test/act/1",
                "Chỉ xác nhận <b>hóa đơn</b> & phần của bạn.",
            )
        ]
    )
    assert guide.startswith("• <b>Xác nhận</b>: ")
    assert "&lt;b&gt;hóa đơn&lt;/b&gt; &amp; phần" in guide
    assert "<b>hóa đơn</b>" not in guide


async def _event(db, tenant_id, *, creator_id, status="open", title="Court night"):
    from courtpay.models.event import Event

    event = Event(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        title=title,
        status=status,
        created_by_member_id=creator_id,
    )
    db.add(event)
    await db.flush()
    return event


@pytest.mark.asyncio
async def test_event_rsvp_links_are_minted_only_for_an_open_event_and_an_account(
    db_session,
):
    from courtpay.models.user import User

    tenant_id = uuid.uuid4()
    user = User(id=uuid.uuid4(), email="rsvp@x.dev", password_hash="x", name="Rsvp")
    db_session.add(user)
    await db_session.flush()
    member = await _member(db_session, tenant_id)
    member.user_id = user.id
    await db_session.flush()
    ghost = await _member(db_session, tenant_id, name="Ghost")
    event = await _event(db_session, tenant_id, creator_id=member.id)

    live = await _enqueue(
        db_session,
        type_="event_reminder",
        member=member,
        metadata={"event_id": str(event.id), "event_status": "open"},
        tenant_id=tenant_id,
    )
    rows = await store.link_rows(db_session, live)
    assert [(action, label) for action, label, *_ in rows] == [
        ("join", "Tham gia"),
        ("decline", "Từ chối"),
    ]

    # The email/Telegram dispatchers read those same links during prepare().
    from unittest.mock import patch

    with (
        patch("courtpay.config.settings.EMAIL_ENABLED", True),
        patch("courtpay.config.settings.SMTP_HOST", "smtp.test"),
    ):
        target = await EmailDispatcher(db_session).prepare(live)
    assert [label for label, *_ in target.links] == ["Tham gia", "Từ chối"]
    content = NotificationContent.from_notification(
        live, deep_link="https://app.test/t/x/share/events/e1"
    )
    body = EmailDispatcher._render_plain("An", content, list(target.links))
    assert "Tham gia: http://localhost:3000/act/" in body
    assert "Từ chối: http://localhost:3000/act/" in body

    closed = await _enqueue(
        db_session,
        type_="event_reminder",
        member=member,
        metadata={"event_id": str(event.id), "event_status": "voting_closed"},
        tenant_id=tenant_id,
    )
    assert await store.link_rows(db_session, closed) == []

    # A ghost cannot call the vote route, so it gets no working link either.
    ghost_notif = await _enqueue(
        db_session,
        type_="event_reminder",
        member=ghost,
        metadata={"event_id": str(event.id), "event_status": "open"},
        tenant_id=tenant_id,
    )
    assert await store.link_rows(db_session, ghost_notif) == []


@pytest.mark.asyncio
async def test_event_rsvp_links_record_the_vote(db_session):
    from sqlalchemy import select as sa_select

    from courtpay.models.event import EventVote
    from courtpay.models.user import User
    from courtpay.services.notifications.actions import executor

    tenant_id = uuid.uuid4()
    user = User(id=uuid.uuid4(), email="voter@x.dev", password_hash="x", name="Voter")
    db_session.add(user)
    await db_session.flush()
    member = await _member(db_session, tenant_id, name="Voter")
    member.user_id = user.id
    await db_session.flush()
    event = await _event(db_session, tenant_id, creator_id=member.id)

    async def rsvp(action: str) -> dict:
        notif = await _enqueue(
            db_session,
            type_="event_reminder",
            member=member,
            metadata={"event_id": str(event.id), "event_status": "open"},
            tenant_id=tenant_id,
        )
        rows = await store.link_rows(db_session, notif)
        link = next(row for row in rows if row[0] == action)
        result = await executor.execute(db_session, link[3])
        await db_session.commit()
        return result

    assert (await rsvp("join"))["decision"] == "yes"
    vote = (
        await db_session.execute(
            sa_select(EventVote).where(EventVote.event_id == event.id)
        )
    ).scalar_one()
    assert vote.vote_kind == "yes"

    # The decline link is minted on a fresh message; using one action revokes
    # the member's other links on that event.
    assert (await rsvp("decline"))["decision"] == "no"
    await db_session.refresh(vote)
    assert vote.vote_kind == "no"
