"""A decision taken anywhere settles the notification everywhere.

Email and Telegram buttons run through ``/api/notifications/actions/{token}``;
the app buttons run through the authenticated domain endpoints. Both must leave
the inbox in the same state: the recipient's notification read, and no button
for a decision that is already spent.
"""

import uuid
from datetime import datetime

import pytest
from sqlalchemy import select

from courtpay.auth.jwt import create_token
from courtpay.models.notification import Notification
from courtpay.models.notification_action_token import NotificationActionToken
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.models.user import User
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.notifications.actions import tokens
from courtpay.services.settlements.service import SettlementService


async def _account(db_session, tenant_id, name):
    user = User(
        id=uuid.uuid4(),
        email=f"{uuid.uuid4().hex[:10]}@example.com",
        name=name,
    )
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=user.id,
        name=name,
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([user, member])
    await db_session.flush()
    return user, member


async def _pending_cash_out(db_session):
    tenant_id = uuid.uuid4()
    _, payer = await _account(db_session, tenant_id, "Payer")
    user, debtor = await _account(db_session, tenant_id, "Debtor")
    cash_out = await CashOutService(db_session).create(
        tenant_id=tenant_id,
        created_by=payer.id,
        paid_by=payer.id,
        title="Court",
        category="court",
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 100_000,
                "discount_amount": 0,
                "participant_ids": [payer.id, debtor.id],
            }
        ],
    )
    notification = (
        await db_session.execute(
            select(Notification).where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == debtor.id,
                Notification.type == "cash_out_approval",
            )
        )
    ).scalar_one()
    row = (
        await db_session.execute(
            select(NotificationActionToken).where(
                NotificationActionToken.notification_id == notification.id,
                NotificationActionToken.action == "approve",
            )
        )
    ).scalar_one()
    return tenant_id, user, payer, debtor, cash_out, notification, row


def _headers(user, tenant_id):
    token = create_token(str(user.id), extra_payload={"tenant_id": str(tenant_id)})
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_link_execution_marks_notification_read_and_drops_actions(
    async_client, db_session
):
    _, _, _, _, _, notification, row = await _pending_cash_out(db_session)
    await db_session.commit()

    response = await async_client.post(
        f"/api/notifications/actions/{tokens.encode(row)}"
    )
    assert response.status_code == 200

    await db_session.refresh(notification)
    assert notification.is_read is True
    assert "actions" not in (notification.notif_metadata or {})


@pytest.mark.asyncio
async def test_settlement_link_confirmation_settles_notification(
    async_client, db_session
):
    tenant_id = uuid.uuid4()
    _, debtor = await _account(db_session, tenant_id, "Debtor")
    _, creditor = await _account(db_session, tenant_id, "Creditor")
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=debtor.id,
            to_member_id=creditor.id,
            amount=50_000,
            description="Debt",
            created_by=debtor.id,
            status="pending",
            settlement_method="manual",
            source="manual",
        )
    )
    await db_session.flush()

    await SettlementService(db_session).get_or_create_batch(
        tenant_id, debtor.id, creditor.id, created_by=debtor.id
    )
    notification = (
        await db_session.execute(
            select(Notification).where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == creditor.id,
                Notification.type == "settlement_created",
            )
        )
    ).scalar_one()
    row = (
        await db_session.execute(
            select(NotificationActionToken).where(
                NotificationActionToken.notification_id == notification.id,
                NotificationActionToken.action == "confirm",
            )
        )
    ).scalar_one()
    await db_session.commit()

    response = await async_client.post(
        f"/api/notifications/actions/{tokens.encode(row)}"
    )
    assert response.status_code == 200

    await db_session.refresh(notification)
    assert notification.is_read is True
    assert "actions" not in (notification.notif_metadata or {})


@pytest.mark.asyncio
async def test_in_app_vote_spends_the_link_and_settles_the_notification(
    db_session,
):
    _, _, _, debtor, cash_out, notification, row = await _pending_cash_out(db_session)

    await CashOutService(db_session).cast_vote(cash_out.id, debtor.id, "approve")
    await db_session.flush()
    await db_session.refresh(notification)
    await db_session.refresh(row)

    assert row.revoked_at is not None
    assert notification.is_read is True
    assert "actions" not in (notification.notif_metadata or {})


@pytest.mark.asyncio
async def test_closing_a_target_drops_other_members_buttons_but_not_their_read_state(
    db_session,
):
    _, _, payer, _, cash_out, notification, _ = await _pending_cash_out(db_session)

    await CashOutService(db_session).cancel(cash_out.id, actor_member_id=payer.id)
    await db_session.refresh(notification)

    assert notification.is_read is False
    assert "actions" not in (notification.notif_metadata or {})


@pytest.mark.asyncio
async def test_list_hides_buttons_whose_links_are_no_longer_live(
    async_client, db_session
):
    """Old rows may still carry actions: the read API must not offer them."""
    tenant_id, user, _, _, _, notification, _ = await _pending_cash_out(db_session)
    rows = (
        await db_session.execute(
            select(NotificationActionToken).where(
                NotificationActionToken.notification_id == notification.id
            )
        )
    ).scalars()
    for row in rows:
        row.revoked_at = datetime.now()
    await db_session.commit()

    response = await async_client.get(
        f"/api/notifications/{tenant_id}", headers=_headers(user, tenant_id)
    )
    assert response.status_code == 200
    body = response.json()
    item = next(n for n in body["items"] if n["id"] == str(notification.id))
    assert "actions" not in (item["notif_metadata"] or {})


async def _cached_card(async_client, user, tenant_id, notification_id):
    """The inbox as a client cached it, before any decision."""
    response = await async_client.get(
        f"/api/notifications/{tenant_id}", headers=_headers(user, tenant_id)
    )
    assert response.status_code == 200
    item = next(n for n in response.json()["items"] if n["id"] == str(notification_id))
    return {action["id"]: action["url"] for action in item["notif_metadata"]["actions"]}


def _post(client, url, user, tenant_id):
    return client.post(url, headers=_headers(user, tenant_id))


@pytest.mark.asyncio
async def test_replaying_a_cached_card_after_a_link_decision_is_refused(
    async_client, db_session
):
    """GET inbox -> signed approve -> replay the cached card: one decision only."""
    tenant_id, user, _, _, cash_out, notification, row = await _pending_cash_out(
        db_session
    )
    cached = await _cached_card(async_client, user, tenant_id, notification.id)
    assert f"notification_id={notification.id}" in cached["approve"]
    await db_session.commit()

    link = await async_client.post(f"/api/notifications/actions/{tokens.encode(row)}")
    assert link.status_code == 200

    replay = await _post(async_client, cached["approve"], user, tenant_id)
    assert replay.status_code == 409
    opposite = await _post(async_client, cached["reject"], user, tenant_id)
    assert opposite.status_code == 409

    await db_session.refresh(cash_out)
    assert cash_out.approvals_count == 1


@pytest.mark.asyncio
async def test_replaying_a_cached_card_after_an_app_press_is_refused(
    async_client, db_session
):
    tenant_id, user, _, _, cash_out, notification, _ = await _pending_cash_out(
        db_session
    )
    cached = await _cached_card(async_client, user, tenant_id, notification.id)
    await db_session.commit()

    first = await _post(async_client, cached["approve"], user, tenant_id)
    assert first.status_code == 200
    again = await _post(async_client, cached["approve"], user, tenant_id)
    assert again.status_code == 409
    opposite = await _post(async_client, cached["reject"], user, tenant_id)
    assert opposite.status_code == 409

    await db_session.refresh(cash_out)
    assert cash_out.approvals_count == 1


@pytest.mark.asyncio
async def test_the_cash_out_page_can_still_change_a_deliberate_vote(
    async_client, db_session
):
    """Only the notification card is one-shot; the domain page is not."""
    tenant_id, user, _, debtor, cash_out, notification, _ = await _pending_cash_out(
        db_session
    )
    cached = await _cached_card(async_client, user, tenant_id, notification.id)
    await db_session.commit()

    first = await _post(async_client, cached["approve"], user, tenant_id)
    assert first.status_code == 200

    # No notification id: the finance page changes the same vote on purpose.
    page = await async_client.post(
        f"/api/tenants/{tenant_id}/cash-outs/{cash_out.id}/reject",
        headers=_headers(user, tenant_id),
    )
    assert page.status_code == 200

    await db_session.refresh(cash_out)
    approvals = {a.member_id: a.decision for a in cash_out.approvals}
    assert approvals[debtor.id] == "reject"


@pytest.mark.asyncio
async def test_settlement_card_replay_is_refused(async_client, db_session):
    tenant_id = uuid.uuid4()
    _, debtor = await _account(db_session, tenant_id, "Debtor")
    creditor_user, creditor = await _account(db_session, tenant_id, "Creditor")
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=debtor.id,
            to_member_id=creditor.id,
            amount=50_000,
            description="Debt",
            created_by=debtor.id,
            status="pending",
            settlement_method="manual",
            source="manual",
        )
    )
    await db_session.flush()
    await SettlementService(db_session).get_or_create_batch(
        tenant_id, debtor.id, creditor.id, created_by=debtor.id
    )
    notification = (
        await db_session.execute(
            select(Notification).where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == creditor.id,
                Notification.type == "settlement_created",
            )
        )
    ).scalar_one()
    cached = await _cached_card(async_client, creditor_user, tenant_id, notification.id)
    await db_session.commit()

    headers = _headers(creditor_user, tenant_id)
    # A partial payment leaves the batch pending: only the card's one-shot
    # guard, not the target state, can refuse the replay.
    first = await async_client.post(
        cached["confirm"], headers=headers, json={"paid_amount": 20_000}
    )
    assert first.status_code == 200, first.text
    replay = await async_client.post(
        cached["confirm"], headers=headers, json={"paid_amount": 20_000}
    )
    assert replay.status_code == 409

    batch = await SettlementService(db_session).get_batch_for_tenant(
        uuid.UUID(notification.notif_metadata["batch_id"]), tenant_id
    )
    assert batch is not None and batch.paid_amount == 20_000


@pytest.mark.asyncio
async def test_event_card_replay_is_refused(async_client, db_session):
    from courtpay.models.event import Event
    from courtpay.services.notifications.outbox import NotificationOutbox

    tenant_id = uuid.uuid4()
    user, member = await _account(db_session, tenant_id, "Voter")
    user.email_verified_at = datetime.now()
    event = Event(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        title="Court night",
        status="open",
        created_by_member_id=member.id,
    )
    db_session.add(event)
    await db_session.flush()
    from courtpay.services.events.service import _rsvp_actions

    notification = await NotificationOutbox(db_session).enqueue(
        tenant_id=tenant_id,
        member_id=member.id,
        type="event_created",
        title="Court night",
        message="RSVP",
        notif_metadata={
            "event_id": str(event.id),
            "event_status": "open",
            **_rsvp_actions(tenant_id, event.id),
        },
        channels=("in_app",),
    )
    cached = await _cached_card(async_client, user, tenant_id, notification.id)
    await db_session.commit()

    headers = _headers(user, tenant_id)
    first = await async_client.post(
        cached["join"], headers=headers, json={"vote_kind": "yes"}
    )
    assert first.status_code == 201
    replay = await async_client.post(
        cached["join"], headers=headers, json={"vote_kind": "yes"}
    )
    assert replay.status_code == 409
    opposite = await async_client.post(
        cached["decline"], headers=headers, json={"vote_kind": "no"}
    )
    assert opposite.status_code == 409
