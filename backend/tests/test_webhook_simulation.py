"""Tests for SePay webhook simulation end-to-end."""
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transfer import Transfer
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.models.payment import PaymentWebhook
from app.shared.repository import SQLAlchemyRepository
from sqlalchemy import select


def _sepay_headers(secret: str) -> dict[str, str]:
    return {"Authorization": f"Apikey {secret}"}


def _sepay_payload(transaction_id: str, amount: int, content: str, description: str | None = None) -> dict:
    return {
        "transferAmount": amount,
        "id": transaction_id,
        "transferType": "in",
        "content": content,
        "description": description,
    }


async def _get_tenant_secret(db_session: AsyncSession, tenant_id: uuid.UUID) -> str:
    tenant_repo = SQLAlchemyRepository(Tenant, db_session)
    tenant = await tenant_repo.get_by_id(tenant_id)
    assert tenant is not None
    assert tenant.webhook_secret is not None
    return tenant.webhook_secret


@pytest.mark.asyncio
async def test_sepay_webhook_creates_topup_transfer(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "webhook@example.com",
            "password": "Pass123!",
            "name": "Webhook User",
            "phone": "0900000000",
        },
    )
    token = register_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Webhook Tenant"},
    )
    tenant = tenant_response.json()
    tenant_id = uuid.UUID(tenant["id"])

    member_response = await async_client.post(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
        json={"name": "John Doe", "phone": "0901234567", "role": "member"},
    )
    member_id = uuid.UUID(member_response.json()["id"])

    webhook_response = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        headers=_sepay_headers(await _get_tenant_secret(db_session, tenant_id)),
        json=_sepay_payload(
            "SEPAY_TRANSACTION_12345",
            150000,
            "0901234567",
            "Badminton fee payment",
        ),
    )
    assert webhook_response.status_code == 200
    assert webhook_response.json() == {"success": True}

    # Should create a Transfer with from_member_id=None (topup)
    # Use raw select for NULL query since get_all(from_member_id=None) generates wrong SQL
    stmt = select(Transfer).where(
        Transfer.tenant_id == tenant_id,
        Transfer.from_member_id.is_(None),
        Transfer.source == "sepay",
    )
    result = await db_session.execute(stmt)
    transfers = result.scalars().all()
    assert len(transfers) == 1
    transfer = transfers[0]
    assert transfer.amount == 150000
    assert transfer.status == "completed"
    assert transfer.from_member_id is None
    assert transfer.to_member_id == member_id
    assert transfer.source == "sepay"

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    member = await member_repo.get_by_id(member_id)
    assert member.balance == 150000

    webhook_repo = SQLAlchemyRepository(PaymentWebhook, db_session)
    webhooks = await webhook_repo.get_all(tenant_id=tenant_id)
    assert len(webhooks) == 1
    assert webhooks[0].provider_transaction_id == "SEPAY_TRANSACTION_12345"
    assert webhooks[0].status == "applied"


@pytest.mark.asyncio
async def test_sepay_webhook_auto_registers_ghost(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "ghost@example.com",
            "password": "Pass123!",
            "name": "Ghost Creator",
        },
    )
    token = register_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Ghost Tenant"},
    )
    tenant = tenant_response.json()
    tenant_id = uuid.UUID(tenant["id"])

    webhook_response = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        headers=_sepay_headers(await _get_tenant_secret(db_session, tenant_id)),
        json=_sepay_payload(
            "SEPAY_GHOST_123",
            200000,
            "0999999999",
            "Payment from new person",
        ),
    )
    assert webhook_response.status_code == 200
    assert webhook_response.json() == {"success": True}

    # Verify ghost member was created
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await member_repo.get_all(tenant_id=tenant_id)
    ghost_member = next((m for m in members if m.phone == "0999999999"), None)

    assert ghost_member is not None
    assert ghost_member.name == "Guest (0999999999)"
    assert ghost_member.user_id is None
    assert ghost_member.balance == 200000


@pytest.mark.asyncio
async def test_sepay_webhook_duplicate_ignored(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "duplicate@example.com",
            "password": "Pass123!",
            "name": "Duplicate Test",
            "phone": "0900000001",
        },
    )
    token = register_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Duplicate Tenant"},
    )
    tenant = tenant_response.json()
    tenant_id = uuid.UUID(tenant["id"])

    member_response = await async_client.post(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
        json={"name": "Member One", "phone": "0901111111"},
    )
    member_id = uuid.UUID(member_response.json()["id"])

    # First webhook
    payload = _sepay_payload(
        "DUPLICATE_TEST_123",
        100000,
        "0901111111",
        "First",
    )
    response_1 = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        headers=_sepay_headers(await _get_tenant_secret(db_session, tenant_id)),
        json=payload,
    )
    assert response_1.status_code == 200
    assert response_1.json() == {"success": True}

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    member = await member_repo.get_by_id(member_id)
    assert member.balance == 100000
    first_balance = member.balance

    # Duplicate webhook (same transaction_id)
    response_2 = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        headers=_sepay_headers(await _get_tenant_secret(db_session, tenant_id)),
        json=payload,
    )

    assert response_2.status_code == 200
    assert response_2.json() == {"success": True}

    # Balance should not change
    await db_session.refresh(member)
    assert member.balance == first_balance


@pytest.mark.asyncio
async def test_sepay_webhook_phone_extraction(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "phone@example.com",
            "password": "Pass123!",
            "name": "Phone Test",
        },
    )
    token = register_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Phone Tenant"},
    )
    tenant = tenant_response.json()
    tenant_id = uuid.UUID(tenant["id"])

    test_cases = [
        {"content": "0901234567", "expected_phone": "0901234567"},
        {"content": "0912345678  ", "expected_phone": "0912345678"},
        {"content": "Payment for badminton", "expected_phone": None},
        {"content": "", "expected_phone": None},
    ]

    for i, test_case in enumerate(test_cases):
        if test_case["expected_phone"]:
            member_response = await async_client.post(
                f"/api/tenants/{tenant_id}/members",
                headers=headers,
                json={
                    "name": f"Member {i}",
                    "phone": test_case["expected_phone"],
                },
            )
            assert member_response.status_code == 201
            webhook_response = await async_client.post(
                f"/api/webhooks/sepay/{tenant_id}",
                headers=_sepay_headers(await _get_tenant_secret(db_session, tenant_id)),
                json=_sepay_payload(f"PHONE_TEST_{i}", 50000, test_case["content"]),
            )

            if test_case["expected_phone"]:
                assert webhook_response.status_code == 200
                assert webhook_response.json() == {"success": True}
            else:
                assert webhook_response.status_code == 400


@pytest.mark.asyncio
async def test_sepay_webhook_multiple_members_same_tenant(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "multi@example.com",
            "password": "Pass123!",
            "name": "Multi Test",
        },
    )
    token = register_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Multi Tenant"},
    )
    tenant = tenant_response.json()
    tenant_id = uuid.UUID(tenant["id"])

    member1_response = await async_client.post(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
        json={"name": "Member 1", "phone": "0901111111"},
    )
    member1_id = uuid.UUID(member1_response.json()["id"])

    member2_response = await async_client.post(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
        json={"name": "Member 2", "phone": "0902222222"},
    )
    member2_id = uuid.UUID(member2_response.json()["id"])

    webhook_response_1 = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        headers=_sepay_headers(await _get_tenant_secret(db_session, tenant_id)),
        json=_sepay_payload("MULTI_TEST_1", 100000, "0901111111"),
    )
    webhook_response_2 = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        headers=_sepay_headers(await _get_tenant_secret(db_session, tenant_id)),
        json=_sepay_payload("MULTI_TEST_2", 150000, "0902222222"),
    )

    assert webhook_response_1.status_code == 200
    assert webhook_response_2.status_code == 200

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    member1 = await member_repo.get_by_id(member1_id)
    member2 = await member_repo.get_by_id(member2_id)
    assert member1.balance == 100000
    assert member2.balance == 150000
