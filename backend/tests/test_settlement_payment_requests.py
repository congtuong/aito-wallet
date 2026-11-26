"""Request-payment: a creditor emails the debtor the settlement QR.

Covers the policy boundary too: ghosts keep exactly one in-app entry
(``docs/domain/notifications.md``), so the endpoint refuses to queue an
email for them instead of widening the delivery policy.
"""

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.notification import Notification
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.settlements.payment_requests import (
    EmailNotConfigured,
    EmailNotDeliverable,
    NoBankDetails,
    PaymentRequestForbidden,
    PaymentRequestNotFound,
    PaymentRequestTooSoon,
)
from courtpay.services.settlements.service import SettlementService
from tests.support import link_member_account, reachable_channels


def _ts(minutes: int) -> datetime:
    return datetime.utcnow() - timedelta(minutes=minutes)


async def _transfer(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_id: uuid.UUID,
    to_id: uuid.UUID,
    amount: int,
) -> Transfer:
    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=from_id,
        to_member_id=to_id,
        amount=amount,
        description="debt",
        created_by=from_id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db.add(transfer)
    await db.flush()
    return transfer


async def _linked(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    name: str,
    *,
    email: str | None = None,
    notify_email: bool = True,
    role: str = "member",
):
    member_id = uuid.uuid4()
    user, member = await link_member_account(
        db,
        tenant_id=tenant_id,
        member_id=member_id,
        name=name,
        email=email,
        notify_email=notify_email,
    )
    member.role = role
    await db.flush()
    return user, member


async def _ghost(
    db: AsyncSession, tenant_id: uuid.UUID, name: str, *, email: str | None = None
) -> TenantMember:
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name=name,
        email=email,
        role="member",
        balance=0,
        joined_at=datetime.now(),
    )
    db.add(member)
    await db.flush()
    return member


async def _creditor_with_bank(
    db: AsyncSession, tenant_id: uuid.UUID, name: str = "Creditor"
):
    user, member = await _linked(db, tenant_id, name, role="owner")
    user.bank_bin = "970422"
    user.bank_account_number = "0123456789"
    user.bank_account_name = name.upper()
    await db.flush()
    return user, member


async def _batch(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    debtor_id: uuid.UUID,
    creditor_id: uuid.UUID,
    amount: int,
):
    await _transfer(db, tenant_id, debtor_id, creditor_id, amount)
    service = SettlementService(db)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor_id,
        to_member_id=creditor_id,
        created_by=creditor_id,
        notify=False,
    )
    return service, batch


def _queued(notifications: list[Notification]) -> list[Notification]:
    return [
        n for n in notifications if n.type == "settlement_payment_requested"
    ]


async def _notifications(db: AsyncSession, tenant_id: uuid.UUID):
    rows = await db.execute(
        select(Notification).where(Notification.tenant_id == tenant_id)
    )
    return list(rows.scalars().all())


@pytest.mark.asyncio
async def test_creditor_request_queues_qr_email_to_debtor(db_session):
    """Happy path: debtor gets one row whose email channel is deliverable."""
    tenant_id = uuid.uuid4()
    _, creditor = await _creditor_with_bank(db_session, tenant_id)
    debtor_user, debtor = await _linked(
        db_session, tenant_id, "Debtor", email="debtor@example.com"
    )
    service, batch = await _batch(
        db_session, tenant_id, debtor.id, creditor.id, 180_000
    )

    with reachable_channels(email=True):
        result = await service.request_payment(
            tenant_id=tenant_id,
            batch_id=batch.id,
            actor_member_id=creditor.id,
        )

    assert result.email == "debtor@example.com"
    rows = _queued(await _notifications(db_session, tenant_id))
    assert len(rows) == 1
    row = rows[0]
    assert row.member_id == debtor.id
    assert "email" in row.delivery_status
    assert row.delivery_status["email"]["status"] == "pending"
    assert row.notif_metadata["batch_id"] == str(batch.id)
    assert row.notif_metadata["share_amount"] == 180_000
    assert row.notif_metadata["transfer_count"] == 1
    assert row.notif_metadata["qr_payload"]
    assert row.notif_metadata["bank_details"]["bank_bin"] == "970422"
    assert row.notif_metadata["transfer_content"].startswith("STL")
    assert row.notif_metadata["links"]["share"].endswith("/share/settle")
    # The debtor is the prompt's reader; no decision action is minted.
    assert "actions" not in row.notif_metadata
    assert debtor_user.email == "debtor@example.com"


@pytest.mark.asyncio
async def test_ghost_debtor_is_refused_and_nothing_is_queued(db_session):
    """Policy: ghosts get one in-app entry — this endpoint must not invent email."""
    tenant_id = uuid.uuid4()
    _, creditor = await _creditor_with_bank(db_session, tenant_id)
    debtor = await _ghost(db_session, tenant_id, "Ghost", email="ghost@example.com")
    service, batch = await _batch(
        db_session, tenant_id, debtor.id, creditor.id, 90_000
    )

    with reachable_channels(email=True):
        with pytest.raises(EmailNotDeliverable) as exc:
            await service.request_payment(
                tenant_id=tenant_id,
                batch_id=batch.id,
                actor_member_id=creditor.id,
            )

    assert exc.value.reason == "no_account"
    assert _queued(await _notifications(db_session, tenant_id)) == []


@pytest.mark.asyncio
async def test_opted_out_debtor_is_refused(db_session):
    tenant_id = uuid.uuid4()
    _, creditor = await _creditor_with_bank(db_session, tenant_id)
    _, debtor = await _linked(
        db_session,
        tenant_id,
        "Debtor",
        email="debtor@example.com",
        notify_email=False,
    )
    service, batch = await _batch(
        db_session, tenant_id, debtor.id, creditor.id, 60_000
    )

    with reachable_channels(email=True):
        with pytest.raises(EmailNotDeliverable) as exc:
            await service.request_payment(
                tenant_id=tenant_id,
                batch_id=batch.id,
                actor_member_id=creditor.id,
            )

    assert exc.value.reason == "opted_out"
    assert _queued(await _notifications(db_session, tenant_id)) == []


@pytest.mark.asyncio
async def test_smtp_disabled_refuses_instead_of_silently_queuing(db_session):
    tenant_id = uuid.uuid4()
    _, creditor = await _creditor_with_bank(db_session, tenant_id)
    _, debtor = await _linked(
        db_session, tenant_id, "Debtor", email="debtor@example.com"
    )
    service, batch = await _batch(
        db_session, tenant_id, debtor.id, creditor.id, 60_000
    )

    with reachable_channels(email=False):
        with pytest.raises(EmailNotConfigured):
            await service.request_payment(
                tenant_id=tenant_id,
                batch_id=batch.id,
                actor_member_id=creditor.id,
            )

    assert _queued(await _notifications(db_session, tenant_id)) == []


@pytest.mark.asyncio
async def test_second_request_within_cooldown_is_refused(db_session):
    tenant_id = uuid.uuid4()
    _, creditor = await _creditor_with_bank(db_session, tenant_id)
    _, debtor = await _linked(
        db_session, tenant_id, "Debtor", email="debtor@example.com"
    )
    service, batch = await _batch(
        db_session, tenant_id, debtor.id, creditor.id, 50_000
    )

    with reachable_channels(email=True):
        await service.request_payment(
            tenant_id=tenant_id, batch_id=batch.id, actor_member_id=creditor.id
        )
        with pytest.raises(PaymentRequestTooSoon):
            await service.request_payment(
                tenant_id=tenant_id,
                batch_id=batch.id,
                actor_member_id=creditor.id,
            )

    assert len(_queued(await _notifications(db_session, tenant_id))) == 1


@pytest.mark.asyncio
async def test_cooldown_expires_for_the_same_batch(db_session):
    tenant_id = uuid.uuid4()
    _, creditor = await _creditor_with_bank(db_session, tenant_id)
    _, debtor = await _linked(
        db_session, tenant_id, "Debtor", email="debtor@example.com"
    )
    service, batch = await _batch(
        db_session, tenant_id, debtor.id, creditor.id, 50_000
    )

    with reachable_channels(email=True):
        first = await service.request_payment(
            tenant_id=tenant_id, batch_id=batch.id, actor_member_id=creditor.id
        )
        row = await db_session.get(Notification, first.notification_id)
        assert row is not None
        row.created_at = _ts(10)
        await db_session.flush()
        await service.request_payment(
            tenant_id=tenant_id, batch_id=batch.id, actor_member_id=creditor.id
        )

    assert len(_queued(await _notifications(db_session, tenant_id))) == 2


@pytest.mark.asyncio
async def test_without_bank_details_nothing_is_sent(db_session):
    tenant_id = uuid.uuid4()
    _, creditor = await _linked(db_session, tenant_id, "Creditor", role="owner")
    _, debtor = await _linked(
        db_session, tenant_id, "Debtor", email="debtor@example.com"
    )
    service, batch = await _batch(
        db_session, tenant_id, debtor.id, creditor.id, 40_000
    )

    with reachable_channels(email=True):
        with pytest.raises(NoBankDetails):
            await service.request_payment(
                tenant_id=tenant_id,
                batch_id=batch.id,
                actor_member_id=creditor.id,
            )

    assert _queued(await _notifications(db_session, tenant_id)) == []


@pytest.mark.asyncio
async def test_debtor_cannot_request_payment_from_themselves(db_session):
    tenant_id = uuid.uuid4()
    _, creditor = await _creditor_with_bank(db_session, tenant_id)
    _, debtor = await _linked(
        db_session, tenant_id, "Debtor", email="debtor@example.com"
    )
    service, batch = await _batch(
        db_session, tenant_id, debtor.id, creditor.id, 30_000
    )

    with reachable_channels(email=True):
        with pytest.raises(PaymentRequestForbidden):
            await service.request_payment(
                tenant_id=tenant_id,
                batch_id=batch.id,
                actor_member_id=debtor.id,
            )


@pytest.mark.asyncio
async def test_batch_of_another_tenant_is_not_found(db_session):
    tenant_id = uuid.uuid4()
    other_tenant = uuid.uuid4()
    _, creditor = await _creditor_with_bank(db_session, tenant_id)
    _, debtor = await _linked(
        db_session, tenant_id, "Debtor", email="debtor@example.com"
    )
    service, batch = await _batch(
        db_session, tenant_id, debtor.id, creditor.id, 30_000
    )

    with pytest.raises(PaymentRequestNotFound):
        await service.request_payment(
            tenant_id=other_tenant,
            batch_id=batch.id,
            actor_member_id=creditor.id,
        )


@pytest.mark.asyncio
async def test_resolve_debtor_email_reports_the_reason(db_session):
    tenant_id = uuid.uuid4()
    _, creditor = await _creditor_with_bank(db_session, tenant_id)
    _, reachable = await _linked(
        db_session, tenant_id, "Reachable", email="reachable@example.com"
    )
    _, opted_out = await _linked(
        db_session,
        tenant_id,
        "OptedOut",
        email="opted@example.com",
        notify_email=False,
    )
    ghost = await _ghost(db_session, tenant_id, "Ghost")

    service = SettlementService(db_session)
    with reachable_channels(email=True):
        assert await service.resolve_debtor_email(reachable.id) == (
            "reachable@example.com",
            None,
        )
        assert await service.resolve_debtor_email(opted_out.id) == (
            None,
            "opted_out",
        )
        assert await service.resolve_debtor_email(ghost.id) == (None, "no_account")

    with reachable_channels(email=False):
        assert await service.resolve_debtor_email(reachable.id) == (
            None,
            "email_disabled",
        )


# --- API level: auth, response shape, error envelope -----------------------


async def _register(async_client, monkeypatch, email: str, name: str) -> str:
    from tests.conftest import register_user_via_api

    body = await register_user_via_api(
        async_client,
        email=email,
        name=name,
        password="SecurePass123!",  # pragma: allowlist secret
        monkeypatch=monkeypatch,
    )
    return body["token"]


async def _pair_with_batch(
    async_client, db_session, monkeypatch
) -> tuple[str, dict, uuid.UUID, uuid.UUID]:
    """Creditor-owned tenant, joined debtor, one pending transfer, one batch."""
    creditor_token = await _register(
        async_client, monkeypatch, "payreq-creditor@example.com", "Creditor"
    )
    debtor_token = await _register(
        async_client, monkeypatch, "payreq-debtor@example.com", "Debtor"
    )

    tenant_response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {creditor_token}"},
        json={"name": "Badminton Club"},
    )
    assert tenant_response.status_code == 201
    tenant = tenant_response.json()

    join_response = await async_client.post(
        "/api/tenants/join",
        headers={"Authorization": f"Bearer {debtor_token}"},
        json={"invite_code": tenant["invite_code"]},
    )
    assert join_response.status_code == 201

    creditor_me = (
        await async_client.get(
            f"/api/tenants/{tenant['id']}/members/me",
            headers={"Authorization": f"Bearer {creditor_token}"},
        )
    ).json()
    debtor_me = (
        await async_client.get(
            f"/api/tenants/{tenant['id']}/members/me",
            headers={"Authorization": f"Bearer {debtor_token}"},
        )
    ).json()

    bank_response = await async_client.patch(
        "/api/auth/me/bank-account",
        headers={"Authorization": f"Bearer {creditor_token}"},
        json={
            "bank_bin": "970422",
            "bank_account_number": "0123456789",
            "bank_account_name": "CREDITOR",
        },
    )
    assert bank_response.status_code == 200

    tenant_id = uuid.UUID(tenant["id"])
    await _transfer(
        db_session,
        tenant_id,
        uuid.UUID(debtor_me["id"]),
        uuid.UUID(creditor_me["id"]),
        120_000,
    )

    batch_response = await async_client.post(
        f"/api/tenants/{tenant['id']}/settlements",
        headers={"Authorization": f"Bearer {creditor_token}"},
        json={
            "to_member_id": creditor_me["id"],
            "from_member_id": debtor_me["id"],
        },
    )
    assert batch_response.status_code == 200, batch_response.text
    batch = batch_response.json()["batch"]
    tokens = {
        "creditor": creditor_token,
        "debtor": debtor_token,
        "tenant_id": tenant["id"],
        "creditor_member_id": creditor_me["id"],
        "debtor_member_id": debtor_me["id"],
    }
    return tenant["id"], tokens, uuid.UUID(batch["id"]), tenant_id


@pytest.mark.asyncio
async def test_create_response_exposes_the_deliverable_debtor_email(
    async_client, db_session, monkeypatch
):
    tenant_id, tokens, batch_id, _ = await _pair_with_batch(
        async_client, db_session, monkeypatch
    )

    with reachable_channels(email=True):
        response = await async_client.get(
            f"/api/tenants/{tenant_id}/settlements/{batch_id}",
            headers={"Authorization": f"Bearer {tokens['creditor']}"},
            params={"scope": "tenant"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["debtor_email"] == "payreq-debtor@example.com"
    assert data["debtor_email_reason"] is None


@pytest.mark.asyncio
async def test_ghost_debtor_exposes_reason_not_address(
    async_client, db_session, monkeypatch
):
    tenant_id, tokens, batch_id, tenant_uuid = await _pair_with_batch(
        async_client, db_session, monkeypatch
    )
    ghost = await _ghost(
        db_session,
        tenant_uuid,
        "Ghost",
        email="ghost-payreq@example.com",
    )
    await _transfer(
        db_session,
        tenant_uuid,
        ghost.id,
        uuid.UUID(tokens["creditor_member_id"]),
        45_000,
    )
    batch_response = await async_client.post(
        f"/api/tenants/{tenant_id}/settlements",
        headers={"Authorization": f"Bearer {tokens['creditor']}"},
        json={
            "to_member_id": tokens["creditor_member_id"],
            "from_member_id": str(ghost.id),
        },
    )
    assert batch_response.status_code == 200, batch_response.text
    ghost_batch = batch_response.json()["batch"]["id"]

    with reachable_channels(email=True):
        response = await async_client.get(
            f"/api/tenants/{tenant_id}/settlements/{ghost_batch}",
            headers={"Authorization": f"Bearer {tokens['creditor']}"},
            params={"scope": "tenant"},
        )

    data = response.json()
    assert data["debtor_email"] is None
    assert data["debtor_email_reason"] == "no_account"


@pytest.mark.asyncio
async def test_creditor_endpoint_queues_and_reports_the_address(
    async_client, db_session, monkeypatch
):
    tenant_id, tokens, batch_id, tenant_uuid = await _pair_with_batch(
        async_client, db_session, monkeypatch
    )

    with reachable_channels(email=True):
        response = await async_client.post(
            f"/api/tenants/{tenant_id}/settlements/{batch_id}/request-payment",
            headers={"Authorization": f"Bearer {tokens['creditor']}"},
        )

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["queued"] is True
    assert data["email"] == "payreq-debtor@example.com"
    assert data["remaining_amount"] == 120_000
    rows = _queued(await _notifications(db_session, tenant_uuid))
    assert len(rows) == 1
    assert rows[0].member_id == uuid.UUID(tokens["debtor_member_id"])


@pytest.mark.asyncio
async def test_debtor_cannot_call_the_endpoint(
    async_client, db_session, monkeypatch
):
    tenant_id, tokens, batch_id, _ = await _pair_with_batch(
        async_client, db_session, monkeypatch
    )

    with reachable_channels(email=True):
        response = await async_client.post(
            f"/api/tenants/{tenant_id}/settlements/{batch_id}/request-payment",
            headers={"Authorization": f"Bearer {tokens['debtor']}"},
        )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_endpoint_reports_opted_out_debtor(
    async_client, db_session, monkeypatch
):
    tenant_id, tokens, batch_id, _ = await _pair_with_batch(
        async_client, db_session, monkeypatch
    )
    debtor = await db_session.get(
        TenantMember, uuid.UUID(tokens["debtor_member_id"])
    )
    from courtpay.models.user import User

    user = await db_session.get(User, debtor.user_id)
    user.notify_email = False
    await db_session.flush()

    with reachable_channels(email=True):
        response = await async_client.post(
            f"/api/tenants/{tenant_id}/settlements/{batch_id}/request-payment",
            headers={"Authorization": f"Bearer {tokens['creditor']}"},
        )

    assert response.status_code == 400
    body = response.json()
    assert body["detail"] == "email_not_deliverable"
