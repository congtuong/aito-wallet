"""Tests for SePay webhook simulation end-to-end."""
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transfer import Transfer
from app.models.user import User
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


async def _get_user_secret(db_session: AsyncSession, user_id: uuid.UUID) -> str:
    from app.shared.repository import SQLAlchemyRepository
    user_repo = SQLAlchemyRepository(User, db_session)
    user = await user_repo.get_by_id(user_id)
    assert user is not None
    assert user.webhook_secret is not None
    return user.webhook_secret


@pytest.mark.asyncio
async def test_sepay_webhook_unmatched_no_prefix(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Webhook with content that has no BM/STL prefix should be stored as unmatched."""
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
    user_id = register_response.json()["user_id"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Webhook Tenant"},
    )
    tenant_id = uuid.UUID(tenant_response.json()["id"])

    webhook_response = await async_client.post(
        f"/api/webhooks/sepay/{user_id}",
        headers=_sepay_headers(await _get_user_secret(db_session, uuid.UUID(user_id))),
        json=_sepay_payload(
            "SEPAY_UNMATCHED_1",
            150000,
            "0901234567",
            "Payment without transfer prefix",
        ),
    )
    assert webhook_response.status_code == 200
    assert webhook_response.json() == {"success": True}

    # Should create a PaymentWebhook with status "unmatched" and no tenant_id
    webhook_repo = SQLAlchemyRepository(PaymentWebhook, db_session)
    webhooks = await webhook_repo.get_all(provider_transaction_id="SEPAY_UNMATCHED_1")
    assert len(webhooks) == 1
    assert webhooks[0].status == "unmatched"
    assert webhooks[0].tenant_id is None


@pytest.mark.asyncio
async def test_sepay_webhook_matches_transfer(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Webhook with BM prefix should match a pending transfer."""
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "match@example.com",
            "password": "Pass123!",
            "name": "Match User",
        },
    )
    token = register_response.json()["token"]
    user_id = register_response.json()["user_id"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Match Tenant"},
    )
    tenant_id = uuid.UUID(tenant_response.json()["id"])

    # Ghost deprecation: build members directly. The conftest's
    # ``before_insert`` listener fills ``user_id`` with a synthetic UUID.
    from app.models.tenant_member import TenantMember
    m1 = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=uuid.uuid4(),
        name="Payer",
        phone="0901111111",
        balance=0,
        role="member",
    )
    m2 = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=uuid.uuid4(),
        name="Receiver",
        phone="0902222222",
        balance=0,
        role="member",
    )
    db_session.add_all([m1, m2])
    await db_session.flush()
    payer_id = m1.id
    receiver_id = m2.id

    # Create a pending transfer via the transfers API
    from app.services.transfers.service import TransferService
    from app.database import get_db

    # Use the db_session directly to create a transfer
    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=payer_id,
        to_member_id=receiver_id,
        amount=75000,
        description="Test transfer",
        created_by=payer_id,
        status="pending",
        settlement_method="bank_transfer",
        source="manual",
    )
    db_session.add(transfer)
    await db_session.flush()

    # Send webhook with BM prefix
    webhook_response = await async_client.post(
        f"/api/webhooks/sepay/{user_id}",
        headers=_sepay_headers(await _get_user_secret(db_session, uuid.UUID(user_id))),
        json=_sepay_payload(
            "SEPAY_MATCH_1",
            75000,
            f"BM{transfer.id.hex.upper()}",
            "Bank payment",
        ),
    )
    assert webhook_response.status_code == 200
    assert webhook_response.json() == {"success": True}

    # Should be matched
    webhook_repo = SQLAlchemyRepository(PaymentWebhook, db_session)
    webhooks = await webhook_repo.get_all(provider_transaction_id="SEPAY_MATCH_1")
    assert len(webhooks) == 1
    assert webhooks[0].status == "matched"
    assert webhooks[0].tenant_id == tenant_id

    # Transfer should be completed
    await db_session.refresh(transfer)
    assert transfer.status == "completed"


@pytest.mark.asyncio
async def test_sepay_webhook_duplicate_ignored(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Duplicate webhook (same transaction_id) should return the same record."""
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
    user_id = register_response.json()["user_id"]
    headers = {"Authorization": f"Bearer {token}"}

    await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Duplicate Tenant"},
    )

    payload = _sepay_payload("DUPLICATE_TEST_123", 100000, "random content", "First")

    # First webhook
    response_1 = await async_client.post(
        f"/api/webhooks/sepay/{user_id}",
        headers=_sepay_headers(await _get_user_secret(db_session, uuid.UUID(user_id))),
        json=payload,
    )
    assert response_1.status_code == 200

    # Duplicate webhook
    response_2 = await async_client.post(
        f"/api/webhooks/sepay/{user_id}",
        headers=_sepay_headers(await _get_user_secret(db_session, uuid.UUID(user_id))),
        json=payload,
    )
    assert response_2.status_code == 200

    # Only one webhook record should exist
    webhook_repo = SQLAlchemyRepository(PaymentWebhook, db_session)
    webhooks = await webhook_repo.get_all(provider_transaction_id="DUPLICATE_TEST_123")
    assert len(webhooks) == 1


@pytest.mark.asyncio
async def test_sepay_webhook_rejects_invalid_secret(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Webhook with wrong secret should return 400."""
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "badsecret@example.com",
            "password": "Pass123!",
            "name": "Bad Secret Test",
        },
    )
    user_id = register_response.json()["user_id"]

    webhook_response = await async_client.post(
        f"/api/webhooks/sepay/{user_id}",
        headers=_sepay_headers("wrong_secret"),
        json=_sepay_payload("SEPAY_BAD_SECRET", 50000, "test"),
    )
    assert webhook_response.status_code == 400


@pytest.mark.asyncio
async def test_sepay_webhook_rejects_unknown_user(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Webhook for non-existent user should return 400."""
    fake_user_id = uuid.uuid4()
    webhook_response = await async_client.post(
        f"/api/webhooks/sepay/{fake_user_id}",
        headers=_sepay_headers("any_secret"),
        json=_sepay_payload("SEPAY_FAKE_USER", 50000, "test"),
    )
    assert webhook_response.status_code == 400
