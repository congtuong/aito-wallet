"""The public action endpoints: preview never mutates, execute is one-shot."""

import uuid

import pytest
from sqlalchemy import select

from courtpay.models.notification import Notification
from courtpay.models.notification_action_token import NotificationActionToken
from courtpay.models.tenant_member import TenantMember
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.notifications.actions import tokens


async def _pending_cash_out(db_session):
    tenant_id = uuid.uuid4()
    payer = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_id, name="Payer", role="member",
        balance=0,
    )
    debtor = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_id, name="Debtor", role="member",
        balance=0,
    )
    db_session.add_all([payer, debtor])
    await db_session.flush()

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
    approval = (
        await db_session.execute(
            select(Notification)
            .where(
                Notification.tenant_id == tenant_id,
                Notification.member_id == debtor.id,
                Notification.type == "cash_out_approval",
            )
        )
    ).scalar_one()
    row = (
        await db_session.execute(
            select(NotificationActionToken).where(
                NotificationActionToken.notification_id == approval.id,
                NotificationActionToken.action == "approve",
            )
        )
    ).scalar_one()
    await db_session.commit()
    return tenant_id, debtor, cash_out, row


@pytest.mark.asyncio
async def test_preview_is_read_only_and_execute_is_one_shot(
    async_client, db_session
):
    _, debtor, cash_out, row = await _pending_cash_out(db_session)
    token = tokens.encode(row)

    preview = await async_client.get(f"/api/notifications/actions/{token}")
    assert preview.status_code == 200
    body = preview.json()
    assert body["action"] == "approve"
    assert body["title"]
    assert "xác nhận hóa đơn" in body["description"].lower()

    await db_session.refresh(row)
    assert row.used_at is None

    first = await async_client.post(f"/api/notifications/actions/{token}")
    assert first.status_code == 200

    await db_session.refresh(row)
    assert row.used_at is not None

    refreshed = await db_session.get(type(cash_out), cash_out.id)
    await db_session.refresh(refreshed)
    assert refreshed.approvals_count == 1

    second = await async_client.post(f"/api/notifications/actions/{token}")
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_expired_link_is_gone(async_client, db_session):
    _, _, _, row = await _pending_cash_out(db_session)
    row.expires_at = row.expires_at.replace(year=row.expires_at.year - 1)
    await db_session.commit()

    response = await async_client.get(
        f"/api/notifications/actions/{tokens.encode(row)}"
    )
    assert response.status_code == 410


@pytest.mark.asyncio
async def test_unknown_token_is_not_found(async_client):
    response = await async_client.get("/api/notifications/actions/nonsense.value")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_notification_metadata_carries_no_token(db_session):
    """The read API returns notif_metadata: no link material may live there."""
    _, _, _, row = await _pending_cash_out(db_session)
    notification = await db_session.get(Notification, row.notification_id)
    assert "/act/" not in str(notification.notif_metadata)
    assert "token" not in str(notification.notif_metadata).lower()


@pytest.mark.asyncio
async def test_closing_the_cash_out_revokes_the_links(async_client, db_session):
    """Once the decision is taken, every link for that target stops working."""
    tenant_id, debtor, cash_out, row = await _pending_cash_out(db_session)
    token = tokens.encode(row)

    from courtpay.services.cash_outs.service import CashOutService

    service = CashOutService(db_session)
    current = await service.get_with_participants(cash_out.id)
    for member_id in current.voter_ids:
        current = await service.get_with_participants(cash_out.id)
        if current.status != "pending_approval":
            break
        current = await service.cast_vote(cash_out.id, member_id, "approve")
    await db_session.commit()

    response = await async_client.post(f"/api/notifications/actions/{token}")
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_transfer_approval_link_refreshes_balances(async_client, db_session):
    """The link path bypasses PaymentService, so it must recalculate itself."""
    from courtpay.models.tenant import Tenant
    from courtpay.services.payments.sepay import SePayParser
    from courtpay.services.payments.service import PaymentService
    from courtpay.services.transfers.service import TransferService

    tenant = Tenant(name="Transfer link", invite_code=f"tr-{uuid.uuid4().hex[:8]}")
    db_session.add(tenant)
    await db_session.flush()
    payer = TenantMember(
        tenant_id=tenant.id, name="Payer", phone="0111", balance=0, role="member"
    )
    receiver = TenantMember(
        tenant_id=tenant.id, name="Receiver", phone="0222", balance=0, role="member"
    )
    db_session.add_all([payer, receiver])
    await db_session.flush()

    transfer = await TransferService(db_session).create(
        tenant_id=tenant.id,
        cash_out_id=None,
        from_id=payer.id,
        to_id=receiver.id,
        amount=50_000,
        description="Link approval",
        status="pending",
        settlement_method="bank_transfer",
    )
    await PaymentService(db_session, SePayParser()).request_review(
        tenant.id, transfer.id, payer.id
    )
    notification = (
        await db_session.execute(
            select(Notification).where(
                Notification.member_id == receiver.id,
                Notification.type == "transfer_approval",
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

    # Stale balances: only a real recalculation after the payment resets them.
    payer.balance = -50_000
    receiver.balance = 50_000
    await db_session.commit()

    response = await async_client.post(
        f"/api/notifications/actions/{tokens.encode(row)}"
    )
    assert response.status_code == 200

    await db_session.refresh(payer)
    await db_session.refresh(receiver)
    assert payer.balance == 0
    assert receiver.balance == 0
    assert transfer.status == "completed"


@pytest.mark.asyncio
async def test_cancelling_the_cash_out_revokes_the_links(async_client, db_session):
    """The app's cancel button must also kill the emailed approval buttons."""
    _, _, cash_out, row = await _pending_cash_out(db_session)
    token = tokens.encode(row)

    from courtpay.services.cash_outs.service import CashOutService

    await CashOutService(db_session).cancel(
        cash_out.id, actor_member_id=cash_out.paid_by
    )
    await db_session.commit()

    await db_session.refresh(row)
    assert row.revoked_at is not None
    response = await async_client.post(f"/api/notifications/actions/{token}")
    assert response.status_code == 409
