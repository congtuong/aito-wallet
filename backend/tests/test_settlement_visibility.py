import uuid

import pytest
from httpx import AsyncClient

from courtpay.models.tenant_member import TenantMember
from courtpay.shared.repository import SQLAlchemyRepository


async def _register_user(
    async_client: AsyncClient,
    monkeypatch,
    email: str,
    name: str,
) -> tuple[str, str]:
    from tests.conftest import register_user_via_api

    body = await register_user_via_api(
        async_client,
        email=email,
        name=name,
        password="SecurePass123!",  # pragma: allowlist secret
        monkeypatch=monkeypatch,
    )
    return body["token"], body["user_id"]


async def _create_tenant(async_client: AsyncClient, token: str, name: str = "Club") -> dict:
    response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {token}"},
        json={"name": name},
    )
    assert response.status_code == 201
    return response.json()


async def _join_tenant(async_client: AsyncClient, token: str, invite_code: str) -> None:
    response = await async_client.post(
        "/api/tenants/join",
        headers={"Authorization": f"Bearer {token}"},
        json={"invite_code": invite_code},
    )
    assert response.status_code == 201


async def _member_by_user_id(db_session, tenant_id: uuid.UUID, user_id: str) -> TenantMember:
    repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await repo.get_all(tenant_id=tenant_id)
    return next(member for member in members if str(member.user_id) == user_id)


async def _seed_batch(async_client: AsyncClient, db_session, monkeypatch) -> dict:
    from courtpay.services.settlements.service import SettlementService
    from courtpay.services.transfers.service import TransferService

    admin_token, admin_user_id = await _register_user(async_client, monkeypatch, email="admin-settlement@example.com", name="Admin")
    debtor_token, debtor_user_id = await _register_user(async_client, monkeypatch, email="debtor-settlement@example.com", name="Debtor")
    creditor_token, creditor_user_id = await _register_user(async_client, monkeypatch, email="creditor-settlement@example.com", name="Creditor")
    outsider_token, outsider_user_id = await _register_user(async_client, monkeypatch, email="outsider-settlement@example.com", name="Outsider")

    tenant = await _create_tenant(async_client, admin_token, "Settlement Club")
    await _join_tenant(async_client, debtor_token, tenant["invite_code"])
    await _join_tenant(async_client, creditor_token, tenant["invite_code"])
    await _join_tenant(async_client, outsider_token, tenant["invite_code"])

    tenant_id = uuid.UUID(tenant["id"])
    admin_member = await _member_by_user_id(db_session, tenant_id, admin_user_id)
    debtor_member = await _member_by_user_id(db_session, tenant_id, debtor_user_id)
    creditor_member = await _member_by_user_id(db_session, tenant_id, creditor_user_id)
    outsider_member = await _member_by_user_id(db_session, tenant_id, outsider_user_id)

    transfer_service = TransferService(db_session)
    await transfer_service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=debtor_member.id,
        to_id=creditor_member.id,
        amount=70_000,
        created_by=debtor_member.id,
        status="pending",
    )
    await transfer_service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=debtor_member.id,
        to_id=creditor_member.id,
        amount=30_000,
        created_by=debtor_member.id,
        status="pending",
    )
    await db_session.commit()

    settlement_service = SettlementService(db_session)
    batch = await settlement_service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor_member.id,
        to_member_id=creditor_member.id,
        created_by=debtor_member.id,
    )
    await db_session.commit()

    return {
        "tenant": tenant,
        "batch_id": str(batch.id),
        "admin_token": admin_token,
        "debtor_token": debtor_token,
        "creditor_token": creditor_token,
        "outsider_token": outsider_token,
        "admin_member": admin_member,
        "debtor_member": debtor_member,
        "creditor_member": creditor_member,
        "outsider_member": outsider_member,
    }


@pytest.mark.asyncio
async def test_settlement_list_only_returns_batches_for_participant_by_default(
    async_client: AsyncClient, db_session,
    monkeypatch,
):
    seeded = await _seed_batch(async_client, db_session, monkeypatch)
    tenant_id = seeded["tenant"]["id"]

    debtor_response = await async_client.get(
        f"/api/tenants/{tenant_id}/settlements",
        headers={"Authorization": f"Bearer {seeded['debtor_token']}"},
    )
    outsider_response = await async_client.get(
        f"/api/tenants/{tenant_id}/settlements",
        headers={"Authorization": f"Bearer {seeded['outsider_token']}"},
    )
    admin_response = await async_client.get(
        f"/api/tenants/{tenant_id}/settlements",
        headers={"Authorization": f"Bearer {seeded['admin_token']}"},
    )

    assert debtor_response.status_code == 200
    assert len(debtor_response.json()) == 1

    assert outsider_response.status_code == 200
    assert outsider_response.json() == []

    assert admin_response.status_code == 200
    assert admin_response.json() == []


@pytest.mark.asyncio
async def test_settlement_list_allows_explicit_admin_tenant_scope(
    async_client: AsyncClient, db_session,
    monkeypatch,
):
    seeded = await _seed_batch(async_client, db_session, monkeypatch)
    tenant_id = seeded["tenant"]["id"]

    response = await async_client.get(
        f"/api/tenants/{tenant_id}/settlements?scope=tenant",
        headers={"Authorization": f"Bearer {seeded['admin_token']}"},
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


@pytest.mark.asyncio
async def test_settlement_detail_returns_404_for_unrelated_member(
    async_client: AsyncClient, db_session,
    monkeypatch,
):
    seeded = await _seed_batch(async_client, db_session, monkeypatch)
    tenant_id = seeded["tenant"]["id"]

    response = await async_client.get(
        f"/api/tenants/{tenant_id}/settlements/{seeded['batch_id']}",
        headers={"Authorization": f"Bearer {seeded['outsider_token']}"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_settlement_detail_allows_explicit_admin_tenant_scope(
    async_client: AsyncClient, db_session,
    monkeypatch,
):
    seeded = await _seed_batch(async_client, db_session, monkeypatch)
    tenant_id = seeded["tenant"]["id"]

    response = await async_client.get(
        f"/api/tenants/{tenant_id}/settlements/{seeded['batch_id']}?scope=tenant",
        headers={"Authorization": f"Bearer {seeded['admin_token']}"},
    )

    assert response.status_code == 200
    assert response.json()["batch"]["id"] == seeded["batch_id"]


@pytest.mark.asyncio
async def test_settlement_confirm_rejects_debtor(async_client: AsyncClient, db_session, monkeypatch):
    """A debtor cannot mark their own debt paid.

    Self-reporting is a claim, not evidence of receipt; only the creditor
    (or an admin) may turn it into a settled record.
    """
    seeded = await _seed_batch(async_client, db_session, monkeypatch)
    tenant_id = seeded["tenant"]["id"]

    response = await async_client.post(
        f"/api/tenants/{tenant_id}/settlements/{seeded['batch_id']}/confirm",
        headers={"Authorization": f"Bearer {seeded['debtor_token']}"},
        json={"paid_amount": 100_000},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_settlement_confirm_allows_creditor(async_client: AsyncClient, db_session, monkeypatch):
    """The creditor records the money that arrived."""
    seeded = await _seed_batch(async_client, db_session, monkeypatch)
    tenant_id = seeded["tenant"]["id"]

    response = await async_client.post(
        f"/api/tenants/{tenant_id}/settlements/{seeded['batch_id']}/confirm",
        headers={"Authorization": f"Bearer {seeded['creditor_token']}"},
        json={"paid_amount": 100_000},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "paid"
    assert body["paid_amount"] == 100_000


@pytest.mark.asyncio
async def test_settlement_confirm_rejects_unrelated_member(
    async_client: AsyncClient, db_session,
    monkeypatch,
):
    """Members outside the batch pair still cannot confirm."""
    seeded = await _seed_batch(async_client, db_session, monkeypatch)
    tenant_id = seeded["tenant"]["id"]

    response = await async_client.post(
        f"/api/tenants/{tenant_id}/settlements/{seeded['batch_id']}/confirm",
        headers={"Authorization": f"Bearer {seeded['outsider_token']}"},
        json={"paid_amount": 100_000},
    )

    assert response.status_code == 403
