"""Tests for SePay webhook simulation end-to-end."""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Payment, TenantMember
from app.shared.repository import SQLAlchemyRepository


@pytest.mark.asyncio
async def test_sepay_webhook_creates_payment(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Test that a SePay webhook creates a payment and updates balance."""
    # Create tenant and member
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "webhook@example.com",
            "password": "Pass123!",
            "name": "Webhook User",
            "phone": "0901234567",
        },
    )
    token = register_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Webhook Tenant"},
    )
    tenant_id = uuid.UUID(tenant_response.json()["id"])

    member_response = await async_client.post(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
        json={
            "name": "John Doe",
            "phone": "0901234567",  # This matches the phone in webhook
            "role": "member",
        },
    )
    member_id = uuid.UUID(member_response.json()["id"])

    # Simulate SePay webhook payload
    webhook_payload = {
        "amount": "150000",  # 150k VND
        "transaction_id": "SEPAY_TRANSACTION_12345",
        "content": "0901234567",  # Phone number
        "description": "Badminton fee payment",
        "secret": "test_secret",
    }

    # Send webhook
    webhook_response = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        json=webhook_payload,
    )
    assert webhook_response.status_code == 200
    payment_data = webhook_response.json()
    payment_id = uuid.UUID(payment_data["id"])

    # Verify payment was created
    assert payment_data["amount"] == 150000
    assert payment_data["source"] == "sepay"
    assert payment_data["status"] == "verified"  # Webhook payments are auto-verified
    assert payment_data["transaction_id"] == "SEPAY_TRANSACTION_12345"

    # Verify balance was updated (member balance should increase by payment amount)
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    member = await member_repo.get_by_id(member_id)
    assert member.balance == 150000


@pytest.mark.asyncio
async def test_sepay_webhook_auto_registers_ghost(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Test that webhook creates a ghost member for unknown phone numbers."""
    # Create tenant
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
    tenant_id = uuid.UUID(tenant_response.json()["id"])

    # Simulate webhook from unknown phone number
    webhook_payload = {
        "amount": "200000",
        "transaction_id": "SEPAY_GHOST_123",
        "content": "0999999999",  # Unknown phone
        "description": "Payment from new person",
    }

    # Send webhook
    webhook_response = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        json=webhook_payload,
    )
    assert webhook_response.status_code == 200
    payment_data = webhook_response.json()
    payment_id = uuid.UUID(payment_data["id"])

    # Verify payment was created
    assert payment_data["amount"] == 200000
    assert payment_data["source"] == "sepay"
    assert payment_data["status"] == "verified"

    # Verify ghost member was created
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    members = await member_repo.get_all(tenant_id=tenant_id)
    ghost_member = next((m for m in members if m.phone == "0999999999"), None)

    assert ghost_member is not None
    assert ghost_member.name == "Guest (0999999999)"  # Name defaults to Guest (phone)
    assert ghost_member.user_id is None  # Ghost member has no user
    assert ghost_member.balance == 200000


@pytest.mark.asyncio
async def test_sepay_webhook_duplicate_ignored(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Test that duplicate webhooks (same transaction_id) are ignored."""
    # Create tenant and member
    register_response = await async_client.post(
        "/api/auth/register",
        json={
            "email": "duplicate@example.com",
            "password": "Pass123!",
            "name": "Duplicate Test",
            "phone": "0901111111",
        },
    )
    token = register_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    tenant_response = await async_client.post(
        "/api/tenants",
        headers=headers,
        json={"name": "Duplicate Tenant"},
    )
    tenant_id = uuid.UUID(tenant_response.json()["id"])

    member_response = await async_client.post(
        f"/api/tenants/{tenant_id}/members",
        headers=headers,
        json={
            "name": "Member One",
            "phone": "0901111111",
        },
    )
    member_id = uuid.UUID(member_response.json()["id"])

    # First webhook
    webhook_payload = {
        "amount": "100000",
        "transaction_id": "DUPLICATE_TEST_123",
        "content": "0901111111",
        "description": "First payment",
    }

    webhook_response_1 = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        json=webhook_payload,
    )
    assert webhook_response_1.status_code == 200
    payment_1 = webhook_response_1.json()
    payment_1_id = uuid.UUID(payment_1["id"])

    # Second webhook with same transaction_id
    webhook_response_2 = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        json=webhook_payload,
    )
    assert webhook_response_2.status_code == 200
    payment_2 = webhook_response_2.json()
    payment_2_id = uuid.UUID(payment_2["id"])

    # Should return the same payment (duplicate detection)
    assert payment_1_id == payment_2_id

    # Balance should only be updated once
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    member = await member_repo.get_by_id(member_id)
    assert member.balance == 100000  # Not 200000

    # Verify only one payment exists in database
    payment_repo = SQLAlchemyRepository(Payment, db_session)
    payments = await payment_repo.get_all(tenant_id=tenant_id)
    sepay_payments = [p for p in payments if p.transaction_id == "DUPLICATE_TEST_123"]
    assert len(sepay_payments) == 1


@pytest.mark.asyncio
async def test_sepay_webhook_phone_extraction(
    async_client: AsyncClient,
):
    """Test that phone numbers are correctly extracted from webhook content."""
    # Create tenant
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
    tenant_id = uuid.UUID(tenant_response.json()["id"])

    # Test cases for phone extraction
    test_cases = [
        {
            "content": "0901234567",
            "expected_phone": "0901234567",
            "description": "Plain phone number",
        },
        {
            "content": " 0912345678  ",
            "expected_phone": "0912345678",
            "description": "Phone with whitespace",
        },
        {
            "content": "Payment for badminton",
            "expected_phone": None,
            "description": "No phone number",
        },
        {
            "content": "",
            "expected_phone": None,
            "description": "Empty content",
        },
    ]

    for i, test_case in enumerate(test_cases):
        # Create a member for tests with expected phone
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

        webhook_payload = {
            "amount": "50000",
            "transaction_id": f"PHONE_TEST_{i}",
            "content": test_case["content"],
        }

        webhook_response = await async_client.post(
            f"/api/webhooks/sepay/{tenant_id}",
            json=webhook_payload,
        )

        # For tests with expected phone, should succeed
        if test_case["expected_phone"]:
            assert webhook_response.status_code == 200, f"Failed: {test_case['description']}"
            payment_data = webhook_response.json()
            assert payment_data["status"] == "verified"
        else:
            # For tests without phone, service requires phone to identify member
            assert webhook_response.status_code in (400, 422, 500)


@pytest.mark.asyncio
async def test_sepay_webhook_multiple_members_same_tenant(
    async_client: AsyncClient,
    db_session: AsyncSession,
):
    """Test webhook with multiple members having different phones."""
    # Create tenant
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
    tenant_id = uuid.UUID(tenant_response.json()["id"])

    # Add multiple members with different phones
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

    # Send webhook for member 1
    webhook_payload_1 = {
        "amount": "100000",
        "transaction_id": "MULTI_TEST_1",
        "content": "0901111111",
    }

    webhook_response_1 = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        json=webhook_payload_1,
    )
    assert webhook_response_1.status_code == 200
    payment_1 = webhook_response_1.json()
    assert payment_1["member_id"] == str(member1_id)

    # Send webhook for member 2
    webhook_payload_2 = {
        "amount": "150000",
        "transaction_id": "MULTI_TEST_2",
        "content": "0902222222",
    }

    webhook_response_2 = await async_client.post(
        f"/api/webhooks/sepay/{tenant_id}",
        json=webhook_payload_2,
    )
    assert webhook_response_2.status_code == 200
    payment_2 = webhook_response_2.json()
    assert payment_2["member_id"] == str(member2_id)

    # Verify balances
    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    member1 = await member_repo.get_by_id(member1_id)
    member2 = await member_repo.get_by_id(member2_id)

    assert member1.balance == 100000
    assert member2.balance == 150000
