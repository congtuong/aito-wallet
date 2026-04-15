"""Tests for tenant data isolation - ensure data never leaks across tenants."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Tenant, TenantMember, Payment, CashOut, Transfer
from app.shared.repository import SQLAlchemyRepository


@pytest.mark.asyncio
async def test_member_cannot_see_other_tenant_data(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Test that a member in tenant A cannot access tenant B's data."""
    # Create two users
    user_a_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "usera@example.com",
            "password": "Pass123!",
            "name": "User A",
            "phone": "0901111111",
        },
    )
    user_a_token = user_a_response.json()["token"]
    user_a_headers = {"Authorization": f"Bearer {user_a_token}"}

    user_b_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "userb@example.com",
            "password": "Pass123!",
            "name": "User B",
            "phone": "0902222222",
        },
    )
    user_b_token = user_b_response.json()["token"]
    user_b_headers = {"Authorization": f"Bearer {user_b_token}"}

    # Create two tenants
    tenant_a_response = await async_client.post(
        "/api/tenants",
        headers=user_a_headers,
        json={"name": "Tenant A"},
    )
    tenant_a_id = uuid.UUID(tenant_a_response.json()["id"])

    tenant_b_response = await async_client.post(
        "/api/tenants",
        headers=user_b_headers,
        json={"name": "Tenant B"},
    )
    tenant_b_id = uuid.UUID(tenant_b_response.json()["id"])

    # Add members to each tenant
    member_a_response = await async_client.post(
        f"/api/tenants/{tenant_a_id}/members",
        headers=user_a_headers,
        json={"name": "Member A", "phone": "0903333333"},
    )
    member_a_id = uuid.UUID(member_a_response.json()["id"])

    member_b_response = await async_client.post(
        f"/api/tenants/{tenant_b_id}/members",
        headers=user_b_headers,
        json={"name": "Member B", "phone": "0904444444"},
    )
    member_b_id = uuid.UUID(member_b_response.json()["id"])

    # Create a cash out in tenant A
    cash_out_a_response = await async_client.post(
        f"/cash-outs?tenant_id={tenant_a_id}&created_by={member_a_id}",
        json={
            "paid_by": str(member_a_id),
            "title": "Tenant A Expense",
            "category": "other",
            "line_items": [
                {
                    "description": "Tenant A Expense",
                    "quantity": 1,
                    "unit_price": 100000,
                    "participant_ids": [str(member_a_id)],
                }
            ],
        },
    )
    assert cash_out_a_response.status_code == 201
    cash_out_a_id = uuid.UUID(cash_out_a_response.json()["id"])

    # User B should not be a member of tenant A
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    tenant_a_members = await member_repo.get_all(tenant_id=tenant_a_id)
    user_b_member_in_a = [m for m in tenant_a_members if m.user_id is not None]
    # None of tenant A's members should be user B
    assert len(tenant_a_members) >= 2  # owner + Member A
    assert not any(m.name == "User B" for m in tenant_a_members)

    # User A should only see their own tenant's members
    members_a_list = await async_client.get(
        f"/api/tenants/{tenant_a_id}/members",
        headers=user_a_headers,
    )
    assert members_a_list.status_code == 200
    members_a = members_a_list.json()
    member_names_a = [m["name"] for m in members_a]
    assert "Member A" in member_names_a
    assert "Member B" not in member_names_a

    # User B should only see their own tenant's members
    members_b_list = await async_client.get(
        f"/api/tenants/{tenant_b_id}/members",
        headers=user_b_headers,
    )
    assert members_b_list.status_code == 200
    members_b = members_b_list.json()
    member_names_b = [m["name"] for m in members_b]
    assert "Member B" in member_names_b
    assert "Member A" not in member_names_b


@pytest.mark.asyncio
async def test_payments_isolated_by_tenant(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Test that payments in tenant A don't appear in tenant B queries."""
    # Create two tenants with same owner
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "owner@example.com",
            "password": "Pass123!",
            "name": "Owner",
        },
    )
    owner_token = register_response.json()["token"]
    owner_headers = {"Authorization": f"Bearer {owner_token}"}

    # Create two tenants
    tenant_1_response = await async_client.post(
        "/api/tenants",
        headers=owner_headers,
        json={"name": "Tenant 1"},
    )
    tenant_1_id = uuid.UUID(tenant_1_response.json()["id"])

    tenant_2_response = await async_client.post(
        "/api/tenants",
        headers=owner_headers,
        json={"name": "Tenant 2"},
    )
    tenant_2_id = uuid.UUID(tenant_2_response.json()["id"])

    # Add a member to each tenant
    member_1_response = await async_client.post(
        f"/api/tenants/{tenant_1_id}/members",
        headers=owner_headers,
        json={"name": "Member 1", "phone": "0901111111"},
    )
    member_1_id = uuid.UUID(member_1_response.json()["id"])

    member_2_response = await async_client.post(
        f"/api/tenants/{tenant_2_id}/members",
        headers=owner_headers,
        json={"name": "Member 2", "phone": "0902222222"},
    )
    member_2_id = uuid.UUID(member_2_response.json()["id"])

    # Create payment in tenant 1
    payment_1_response = await async_client.post(
        f"/api/tenants/{tenant_1_id}/payments",
        headers=owner_headers,
        json={
            "member_id": str(member_1_id),
            "amount": 50000,
            "description": "Payment for tenant 1",
        },
    )
    assert payment_1_response.status_code == 201
    payment_1_id = uuid.UUID(payment_1_response.json()["id"])

    # Create payment in tenant 2
    payment_2_response = await async_client.post(
        f"/api/tenants/{tenant_2_id}/payments",
        headers=owner_headers,
        json={
            "member_id": str(member_2_id),
            "amount": 75000,
            "description": "Payment for tenant 2",
        },
    )
    assert payment_2_response.status_code == 201
    payment_2_id = uuid.UUID(payment_2_response.json()["id"])

    # List payments for tenant 1 - should only see tenant 1 payment
    payments_1 = await async_client.get(
        f"/api/tenants/{tenant_1_id}/payments",
        headers=owner_headers,
    )
    assert payments_1.status_code == 200
    payments_list_1 = payments_1.json()
    assert len(payments_list_1) == 1
    assert payments_list_1[0]["id"] == str(payment_1_id)
    assert payments_list_1[0]["amount"] == 50000

    # List payments for tenant 2 - should only see tenant 2 payment
    payments_2 = await async_client.get(
        f"/api/tenants/{tenant_2_id}/payments",
        headers=owner_headers,
    )
    assert payments_2.status_code == 200
    payments_list_2 = payments_2.json()
    assert len(payments_list_2) == 1
    assert payments_list_2[0]["id"] == str(payment_2_id)
    assert payments_list_2[0]["amount"] == 75000

    # Verify in database that payments are correctly isolated
    payment_repo = SQLAlchemyRepository(Payment, db_session)
    tenant_1_payments = await payment_repo.get_all(tenant_id=tenant_1_id)
    tenant_2_payments = await payment_repo.get_all(tenant_id=tenant_2_id)

    assert len(tenant_1_payments) == 1
    assert len(tenant_2_payments) == 1
    assert tenant_1_payments[0].id != tenant_2_payments[0].id


@pytest.mark.asyncio
async def test_cash_outs_isolated_by_tenant(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Test that cash outs are isolated by tenant."""
    # Create two tenants
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "test@example.com",
            "password": "Pass123!",
            "name": "Test User",
        },
    )
    token = register_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_a_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Tenant A"},
    )
    tenant_a_id = uuid.UUID(tenant_a_response.json()["id"])

    tenant_b_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Tenant B"},
    )
    tenant_b_id = uuid.UUID(tenant_b_response.json()["id"])

    # Add member to tenant A
    member_a_response = await async_client.post(
        f"/api/tenants/{tenant_a_id}/members",
        headers=headers,
        json={"name": "Member A", "phone": "0901111111"},
    )
    member_a_id = uuid.UUID(member_a_response.json()["id"])

    # Add member to tenant B
    member_b_response = await async_client.post(
        f"/api/tenants/{tenant_b_id}/members",
        headers=headers,
        json={"name": "Member B", "phone": "0902222222"},
    )
    member_b_id = uuid.UUID(member_b_response.json()["id"])

    # Create cash out in tenant A
    cash_out_a_response = await async_client.post(
        f"/cash-outs?tenant_id={tenant_a_id}&created_by={member_a_id}",
        json={
            "paid_by": str(member_a_id),
            "title": "Tenant A Cash Out",
            "category": "booking",
            "line_items": [
                {
                    "description": "Tenant A Cash Out",
                    "quantity": 1,
                    "unit_price": 200000,
                    "participant_ids": [str(member_a_id)],
                }
            ],
        },
    )
    assert cash_out_a_response.status_code == 201
    cash_out_a_id = uuid.UUID(cash_out_a_response.json()["id"])

    # Create cash out in tenant B
    cash_out_b_response = await async_client.post(
        f"/cash-outs?tenant_id={tenant_b_id}&created_by={member_b_id}",
        json={
            "paid_by": str(member_b_id),
            "title": "Tenant B Cash Out",
            "category": "booking",
            "line_items": [
                {
                    "description": "Tenant B Cash Out",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [str(member_b_id)],
                }
            ],
        },
    )
    assert cash_out_b_response.status_code == 201
    cash_out_b_id = uuid.UUID(cash_out_b_response.json()["id"])

    # List cash outs for tenant A
    cash_outs_a = await async_client.get(
        f"/cash-outs?tenant_id={tenant_a_id}",
    )
    assert cash_outs_a.status_code == 200
    cash_outs_list_a = cash_outs_a.json()
    assert len(cash_outs_list_a) == 1
    assert cash_outs_list_a[0]["id"] == str(cash_out_a_id)
    assert cash_outs_list_a[0]["total_amount"] == 200000

    # List cash outs for tenant B
    cash_outs_b = await async_client.get(
        f"/cash-outs?tenant_id={tenant_b_id}",
    )
    assert cash_outs_b.status_code == 200
    cash_outs_list_b = cash_outs_b.json()
    assert len(cash_outs_list_b) == 1
    assert cash_outs_list_b[0]["id"] == str(cash_out_b_id)
    assert cash_outs_list_b[0]["total_amount"] == 300000

    # Verify database isolation
    cash_out_repo = SQLAlchemyRepository(CashOut, db_session)
    tenant_a_cash_outs = await cash_out_repo.get_all(tenant_id=tenant_a_id)
    tenant_b_cash_outs = await cash_out_repo.get_all(tenant_id=tenant_b_id)

    assert len(tenant_a_cash_outs) == 1
    assert len(tenant_b_cash_outs) == 1
    assert tenant_a_cash_outs[0].id != tenant_b_cash_outs[0].id


@pytest.mark.asyncio
async def test_transfers_isolated_by_tenant(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Test that transfers are isolated by tenant."""
    # Create tenant
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "transfer@example.com",
            "password": "Pass123!",
            "name": "Transfer User",
        },
    )
    token = register_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create two tenants
    tenant_1_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Tenant 1"},
    )
    tenant_1_id = uuid.UUID(tenant_1_response.json()["id"])

    tenant_2_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Tenant 2"},
    )
    tenant_2_id = uuid.UUID(tenant_2_response.json()["id"])

    # Add members to tenant 1
    member_1a_response = await async_client.post(
        f"/api/tenants/{tenant_1_id}/members",
        headers=headers,
        json={"name": "Member 1A", "phone": "0901111111"},
    )
    member_1a_id = uuid.UUID(member_1a_response.json()["id"])

    member_1b_response = await async_client.post(
        f"/api/tenants/{tenant_1_id}/members",
        headers=headers,
        json={"name": "Member 1B", "phone": "0902222222"},
    )
    member_1b_id = uuid.UUID(member_1b_response.json()["id"])

    # Add members to tenant 2
    member_2a_response = await async_client.post(
        f"/api/tenants/{tenant_2_id}/members",
        headers=headers,
        json={"name": "Member 2A", "phone": "0903333333"},
    )
    member_2a_id = uuid.UUID(member_2a_response.json()["id"])

    member_2b_response = await async_client.post(
        f"/api/tenants/{tenant_2_id}/members",
        headers=headers,
        json={"name": "Member 2B", "phone": "0904444444"},
    )
    member_2b_id = uuid.UUID(member_2b_response.json()["id"])

    # Create transfer in tenant 1
    transfer_1_response = await async_client.post(
        f"/transfers/{tenant_1_id}",
        json={
            "from_member_id": str(member_1a_id),
            "to_member_id": str(member_1b_id),
            "amount": 50000,
        },
    )
    assert transfer_1_response.status_code == 200
    transfer_1_id = uuid.UUID(transfer_1_response.json()["id"])

    # Create transfer in tenant 2
    transfer_2_response = await async_client.post(
        f"/transfers/{tenant_2_id}",
        json={
            "from_member_id": str(member_2a_id),
            "to_member_id": str(member_2b_id),
            "amount": 75000,
        },
    )
    assert transfer_2_response.status_code == 200
    transfer_2_id = uuid.UUID(transfer_2_response.json()["id"])

    # List transfers for tenant 1
    transfers_1 = await async_client.get(f"/transfers/{tenant_1_id}")
    assert transfers_1.status_code == 200
    transfers_list_1 = transfers_1.json()
    assert len(transfers_list_1) == 1
    assert transfers_list_1[0]["id"] == str(transfer_1_id)

    # List transfers for tenant 2
    transfers_2 = await async_client.get(f"/transfers/{tenant_2_id}")
    assert transfers_2.status_code == 200
    transfers_list_2 = transfers_2.json()
    assert len(transfers_list_2) == 1
    assert transfers_list_2[0]["id"] == str(transfer_2_id)

    # Verify database isolation
    transfer_repo = SQLAlchemyRepository(Transfer, db_session)
    tenant_1_transfers = await transfer_repo.get_all(tenant_id=tenant_1_id)
    tenant_2_transfers = await transfer_repo.get_all(tenant_id=tenant_2_id)

    assert len(tenant_1_transfers) == 1
    assert len(tenant_2_transfers) == 1
    assert tenant_1_transfers[0].id != tenant_2_transfers[0].id
