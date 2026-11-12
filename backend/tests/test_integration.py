"""Integration tests for full user journeys through the API."""
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from courtpay.models.cash_out import CashOut
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.models.user import User
from courtpay.shared.repository import SQLAlchemyRepository


@pytest.mark.asyncio
async def test_full_user_journey(
    async_client: AsyncClient, db_session: AsyncSession, monkeypatch
):
    """Test complete user journey."""
    # Register user
    from tests.conftest import register_user_via_api
    body = await register_user_via_api(
        async_client,
        email="journey@example.com",  # pragma: allowlist secret
        name="Test User",
        password="Test123!",  # pragma: allowlist secret
        monkeypatch=monkeypatch,
    )
    token = body["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create tenant
    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Test Tenant"},
    )
    assert tenant_response.status_code == 201
    tenant = tenant_response.json()
    tenant_id = uuid.UUID(tenant["id"])

    # Get the owner member for this tenant
    # (owner is created automatically when tenant is created)
    members_response = await async_client.get(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
    )
    assert members_response.status_code == 200
    members = members_response.json()["items"]
    owner_member = next((m for m in members if m["role"] == "owner"), None)
    assert owner_member is not None

    # Cash is recorded against invoice debt: close an invoice first.
    from courtpay.models.tenant_member import TenantMember
    from tests.conftest import create_closed_invoice

    creditor = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant_id, name="Creditor", balance=0
    )
    db_session.add(creditor)
    await db_session.flush()
    await create_closed_invoice(
        db_session,
        tenant_id=tenant_id,
        paid_by_id=creditor.id,
        debtor_id=uuid.UUID(owner_member["id"]),
        total_amount=100_000,  # the owner's share is 50000
    )
    await db_session.commit()

    transfer_response = await async_client.post(
        f"/api/tenants/{tenant_id}/payments",
        headers=headers,
        json={"member_id": owner_member["id"], "amount": 50000},
    )
    assert transfer_response.status_code in (200, 201), transfer_response.text
    transfer_data = transfer_response.json()
    assert transfer_data["amount"] == 50000
    assert transfer_data["status"] == "completed"
    assert transfer_data["from_member_id"] == owner_member["id"]
