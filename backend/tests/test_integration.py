"""Integration tests for full user journeys through the API."""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.models import Tenant, TenantMember, User, CashOut, Payment, Transfer
from app.shared.repository import SQLAlchemyRepository


@pytest.mark.asyncio
async def test_full_user_journey(async_client: AsyncClient, db_session: AsyncSession):
    """Test complete user journey: register → create tenant → add members →
    create cash out → close → verify balances → payment → transfer → check final state.
    """
    # Step 1: Register a new user
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "john@example.com",
            "password": "SecurePass123!",
            "name": "John Doe",
            "phone": "0901234567",
        },
    )
    assert register_response.status_code == 200
    register_data = register_response.json()
    token = register_data["token"]
    user_id = uuid.UUID(register_data["user_id"])
    headers = {"Authorization": f"Bearer {token}"}

    # Step 2: Create a tenant
    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Badminton Group A"},
    )
    assert tenant_response.status_code == 201
    tenant_data = tenant_response.json()
    tenant_id = uuid.UUID(tenant_data["id"])

    # Verify user is the owner
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await member_repo.get_all(tenant_id=tenant_id, user_id=user_id)
    assert len(members) == 1
    owner_member = members[0]
    assert owner_member.role == "owner"
    assert owner_member.balance == 0

    # Step 3: Add two more members (ghost members without user accounts)
    member2_response = await async_client.post(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
        json={"name": "Jane Smith", "phone": "0902345678", "role": "member"},
    )
    assert member2_response.status_code == 201
    member2_data = member2_response.json()
    member2_id = uuid.UUID(member2_data["id"])

    member3_response = await async_client.post(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
        json={"name": "Bob Wilson", "phone": "0903456789", "role": "member"},
    )
    assert member3_response.status_code == 201
    member3_data = member3_response.json()
    member3_id = uuid.UUID(member3_data["id"])

    # Step 4: Create a cash out (owner pays for court booking)
    cash_out_response = await async_client.post(
        f"/cash-outs?tenant_id={tenant_id}&created_by={owner_member.id}",
        json={
            "paid_by": str(owner_member.id),
            "title": "Court Booking Saturday",
            "category": "booking",
            "line_items": [
                {
                    "description": "Court Booking Saturday",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [
                        str(owner_member.id),
                        str(member2_id),
                        str(member3_id),
                    ],
                }
            ],
        },
    )
    assert cash_out_response.status_code == 201
    cash_out_data = cash_out_response.json()
    cash_out_id = uuid.UUID(cash_out_data["id"])
    assert cash_out_data["status"] == "open"
    assert cash_out_data["total_amount"] == 300000

    # Step 5: Close the cash out (should update balances)
    close_response = await async_client.post(f"/cash-outs/{cash_out_id}/close")
    assert close_response.status_code == 200
    closed_cash_out = close_response.json()
    assert closed_cash_out["status"] == "closed"
    assert closed_cash_out["closed_at"] is not None

    # Verify balances: owner paid 300k, split 3 ways = 100k each
    # Owner: +300k (paid) - 100k (share) = +200k (positive balance = credit)
    # Member2: -100k (negative balance = debt)
    # Member3: -100k (negative balance = debt)
    await db_session.refresh(owner_member)
    members_after = await member_repo.get_all(tenant_id=tenant_id)
    owner = next(m for m in members_after if m.id == owner_member.id)
    jane = next(m for m in members_after if m.id == member2_id)
    bob = next(m for m in members_after if m.id == member3_id)
    assert owner.balance == 200000
    assert jane.balance == -100000
    assert bob.balance == -100000

    # Step 6: Record a payment from Jane to reduce her debt
    payment_response = await async_client.post(
        f"/api/tenants/{tenant_id}/payments",
        headers=headers,
        json={
            "member_id": str(member2_id),
            "amount": 50000,
            "description": "Partial payment",
        },
    )
    assert payment_response.status_code == 201
    payment_data = payment_response.json()
    payment_id = uuid.UUID(payment_data["id"])
    assert payment_data["status"] == "pending"
    assert payment_data["amount"] == 50000

    # Step 7: Verify the payment
    verify_response = await async_client.patch(
        f"/api/tenants/{tenant_id}/payments/{payment_id}?verifier_id={owner_member.id}",
        json={"status": "verified"},
    )
    assert verify_response.status_code == 200
    verified_payment = verify_response.json()
    assert verified_payment["status"] == "verified"

    # Verify Jane's balance updated: -100k + 50k = -50k
    members_after_payment = await member_repo.get_all(tenant_id=tenant_id)
    jane = next(m for m in members_after_payment if m.id == member2_id)
    assert jane.balance == -50000

    # Step 8: Create a transfer from Jane to Bob
    transfer_response = await async_client.post(
        f"/transfers/{tenant_id}",
        json={
            "from_member_id": str(member2_id),
            "to_member_id": str(member3_id),
            "amount": 30000,
            "description": "Transfer to Bob",
        },
    )
    assert transfer_response.status_code == 200
    transfer_data = transfer_response.json()
    assert transfer_data["amount"] == 30000

    # Verify final balances
    # Formula: payments + cash_outs_paid - shares - transfers_received + transfers_sent
    # Jane: 50k(payment) - 100k(share) + 30k(sent) = -20k
    # Bob: 0 - 100k(share) - 30k(received) = -130k
    # Owner: +300k(paid) - 100k(share) = +200k (unchanged)
    members_final = await member_repo.get_all(tenant_id=tenant_id)
    final_owner = next(m for m in members_final if m.id == owner_member.id)
    final_jane = next(m for m in members_final if m.id == member2_id)
    final_bob = next(m for m in members_final if m.id == member3_id)
    assert final_owner.balance == 200000
    assert final_jane.balance == -20000
    assert final_bob.balance == -130000


@pytest.mark.asyncio
async def test_login_and_auth_flow(async_client: AsyncClient):
    """Test login flow: register → login → get me → use token."""
    # Step 1: Register
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "auth@example.com",
            "password": "AuthPass123!",
            "name": "Auth User",
        },
    )
    assert register_response.status_code == 200
    register_data = register_response.json()
    token1 = register_data["token"]

    # Step 2: Login with same credentials
    login_response = await async_client.post(
        "/api/auth/login",
        json={
            "email": "auth@example.com",
            "password": "AuthPass123!",
        },
    )
    assert login_response.status_code == 200
    login_data = login_response.json()
    token2 = login_data["token"]
    assert login_data["user_id"] == register_data["user_id"]
    assert login_data["name"] == "Auth User"
    assert login_data["email"] == "auth@example.com"

    # Both tokens should work
    headers1 = {"Authorization": f"Bearer {token1}"}
    headers2 = {"Authorization": f"Bearer {token2}"}

    me_response1 = await async_client.get("/api/auth/me", headers=headers1)
    assert me_response1.status_code == 200
    me_data1 = me_response1.json()
    assert me_data1["email"] == "auth@example.com"

    me_response2 = await async_client.get("/api/auth/me", headers=headers2)
    assert me_response2.status_code == 200
    me_data2 = me_response2.json()
    assert me_data2["email"] == "auth@example.com"

    # Invalid token should fail
    bad_headers = {"Authorization": "Bearer invalid_token"}
    bad_response = await async_client.get("/api/auth/me", headers=bad_headers)
    assert bad_response.status_code == 401


@pytest.mark.asyncio
async def test_list_tenants_after_joining(async_client: AsyncClient):
    """Test that a user sees all tenants they are a member of."""
    # Register two users
    user1_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "user1@example.com",
            "password": "Pass123!",
            "name": "User One",
        },
    )
    user1_token = user1_response.json()["token"]
    user1_headers = {"Authorization": f"Bearer {user1_token}"}

    user2_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "user2@example.com",
            "password": "Pass123!",
            "name": "User Two",
        },
    )
    user2_token = user2_response.json()["token"]
    user2_headers = {"Authorization": f"Bearer {user2_token}"}

    # User 1 creates a tenant
    tenant_response = await async_client.post(
        "/api/tenants",
        headers=user1_headers,
        json={"name": "Tenant 1"},
    )
    tenant_data = tenant_response.json()
    invite_code = tenant_data["invite_code"]

    # User 2 joins the tenant
    join_response = await async_client.post(
        "/api/tenants/join",
        headers=user2_headers,
        json={"invite_code": invite_code},
    )
    assert join_response.status_code == 201

    # Both users should see the tenant
    user1_tenants = await async_client.get("/api/tenants", headers=user1_headers)
    assert user1_tenants.status_code == 200
    tenant_list_1 = user1_tenants.json()
    assert len(tenant_list_1) >= 1
    assert any(t["name"] == "Tenant 1" for t in tenant_list_1)

    user2_tenants = await async_client.get("/api/tenants", headers=user2_headers)
    assert user2_tenants.status_code == 200
    tenant_list_2 = user2_tenants.json()
    assert len(tenant_list_2) >= 1
    assert any(t["name"] == "Tenant 1" for t in tenant_list_2)
