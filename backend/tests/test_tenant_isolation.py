"""Tests for tenant data isolation - ensure data never leaks across tenants.

Ghost deprecation: member creation no longer goes through
``POST /api/tenants/{tid}/members``. The test helpers in this file
build members directly via the ORM (the conftest installs a
``before_insert`` listener that fills ``user_id`` with a synthetic
UUID) so we can keep these tests focused on the isolation contract
without depending on the share-token join.
"""
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember


async def _make_member(
    db_session: AsyncSession, tenant_id: uuid.UUID, name: str, phone: str
) -> TenantMember:
    """Insert a real TenantMember with a real user_id."""
    m = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=uuid.uuid4(),
        name=name,
        phone=phone,
        balance=0,
        role="member",
    )
    db_session.add(m)
    await db_session.flush()
    return m


async def _register_and_get_token(
    client: AsyncClient,
    monkeypatch,
    *,
    email: str,
    password: str,
    name: str,
    phone: str,
) -> tuple[str, str]:
    """Register a new user; return ``(token, user_id)``."""
    from tests.conftest import register_user_via_api

    body = await register_user_via_api(
        client,
        email=email,
        name=name,
        password=password,
        monkeypatch=monkeypatch,
    )
    return body["token"], body["user_id"]


@pytest.mark.asyncio
async def test_member_cannot_see_other_tenant_data(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch,
):
    """Test that a member in tenant A cannot access tenant B's data."""
    user_a_token, _ = await _register_and_get_token(
        async_client,
        monkeypatch,
        email="usera@example.com",
        password="Pass123!",
        name="User A",
        phone="0901111111",
    )
    user_a_headers = {"Authorization": f"Bearer {user_a_token}"}

    user_b_token, _ = await _register_and_get_token(
        async_client,
        monkeypatch,
        email="userb@example.com",
        password="Pass123!",
        name="User B",
        phone="0902222222",
    )
    user_b_headers = {"Authorization": f"Bearer {user_b_token}"}

    # Create two tenants
    tenant_a_response = await async_client.post(
        "/api/tenants", headers=user_a_headers, json={"name": "Tenant A"}
    )
    tenant_a = tenant_a_response.json()
    tenant_a_id = uuid.UUID(tenant_a["id"])

    tenant_b_response = await async_client.post(
        "/api/tenants", headers=user_b_headers, json={"name": "Tenant B"}
    )
    tenant_b = tenant_b_response.json()
    tenant_b_id = uuid.UUID(tenant_b["id"])

    # Build members directly (ghost deprecation: no more POST /members)
    member_a = await _make_member(db_session, tenant_a_id, "Member A", "0909990001")
    member_b = await _make_member(db_session, tenant_b_id, "Member B", "0909990002")

    # Create cash out in tenant A
    cash_out_a_response = await async_client.post(
        f"/api/tenants/{tenant_a_id}/cash-outs",
        headers=user_a_headers,
        json={
            "paid_by": str(member_a.id),
            "title": "Tenant A Expense",
            "category": "other",
            "line_items": [
                {
                    "description": "Tenant A Expense",
                    "quantity": 1,
                    "unit_price": 100000,
                    "participant_ids": [str(member_a.id)],
                }
            ],
        },
    )
    assert cash_out_a_response.status_code == 201
    cash_out_a_id = cash_out_a_response.json()["id"]

    # User B should not see tenant A's cash out
    cash_outs_b = await async_client.get(
        f"/api/tenants/{tenant_b_id}/cash-outs", headers=user_b_headers
    )
    assert cash_outs_b.status_code == 200
    cash_outs_b_data = cash_outs_b.json()
    assert len(cash_outs_b_data["items"]) == 0

    # User A should see their cash out
    cash_outs_a = await async_client.get(
        f"/api/tenants/{tenant_a_id}/cash-outs", headers=user_a_headers
    )
    assert cash_outs_a.status_code == 200
    cash_outs_a_data = cash_outs_a.json()
    assert len(cash_outs_a_data["items"]) == 1
    assert cash_outs_a_data["items"][0]["id"] == cash_out_a_id

    # User B should not be able to access tenant A's cash out directly
    cash_out_b_access = await async_client.get(
        f"/api/tenants/{tenant_b_id}/cash-outs/{cash_out_a_id}",
        headers=user_b_headers,
    )
    assert cash_out_b_access.status_code == 404


@pytest.mark.asyncio
async def test_payments_isolated_by_tenant(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch,
):
    """Test that payments in tenant A don't appear in tenant B queries."""
    user_a_token, _ = await _register_and_get_token(
        async_client,
        monkeypatch,
        email="owner-a@example.com",
        password="Pass123!",
        name="Owner A",
        phone="0901111111",
    )
    user_a_headers = {"Authorization": f"Bearer {user_a_token}"}

    user_b_token, _ = await _register_and_get_token(
        async_client,
        monkeypatch,
        email="owner-b@example.com",
        password="Pass123!",
        name="Owner B",
        phone="0902222222",
    )
    user_b_headers = {"Authorization": f"Bearer {user_b_token}"}

    tenant_a_response = await async_client.post(
        "/api/tenants", headers=user_a_headers, json={"name": "Tenant A"}
    )
    tenant_a_id = uuid.UUID(tenant_a_response.json()["id"])

    tenant_b_response = await async_client.post(
        "/api/tenants", headers=user_b_headers, json={"name": "Tenant B"}
    )
    tenant_b_id = uuid.UUID(tenant_b_response.json()["id"])

    member_a = await _make_member(db_session, tenant_a_id, "Member A", "0909990001")
    member_a2 = await _make_member(db_session, tenant_a_id, "Member A2", "0909990002")

    # The payments list holds top-ups (receipts with no sender). Cash recorded
    # by hand now settles invoice debt instead of minting one, so seed the row.
    from courtpay.services.transfers.service import TransferService

    topup_a = await TransferService(db_session).create(
        tenant_id=tenant_a_id,
        cash_out_id=None,
        from_id=None,
        to_id=member_a.id,
        amount=50000,
        description="Tenant A topup",
        created_by=member_a.id,
        status="completed",
        source="webhook",
    )
    payment_a_id = str(topup_a.id)

    payments_b = await async_client.get(
        f"/api/tenants/{tenant_b_id}/payments", headers=user_b_headers
    )
    assert payments_b.status_code == 200
    payments_b_data = payments_b.json()
    assert len(payments_b_data["items"]) == 0

    payments_a = await async_client.get(
        f"/api/tenants/{tenant_a_id}/payments", headers=user_a_headers
    )
    assert payments_a.status_code == 200
    payments_a_data = payments_a.json()
    assert len(payments_a_data["items"]) == 1
    assert payments_a_data["items"][0]["id"] == payment_a_id


@pytest.mark.asyncio
async def test_cash_outs_isolated_by_tenant(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch,
):
    """Test that cash outs in tenant A don't appear in tenant B queries."""
    user_a_token, _ = await _register_and_get_token(
        async_client,
        monkeypatch,
        email="owner-a@example.com",
        password="Pass123!",
        name="Owner A",
        phone="0901111111",
    )
    user_a_headers = {"Authorization": f"Bearer {user_a_token}"}

    user_b_token, _ = await _register_and_get_token(
        async_client,
        monkeypatch,
        email="owner-b@example.com",
        password="Pass123!",
        name="Owner B",
        phone="0902222222",
    )
    user_b_headers = {"Authorization": f"Bearer {user_b_token}"}

    tenant_a_response = await async_client.post(
        "/api/tenants", headers=user_a_headers, json={"name": "Tenant A"}
    )
    tenant_a_id = uuid.UUID(tenant_a_response.json()["id"])

    tenant_b_response = await async_client.post(
        "/api/tenants", headers=user_b_headers, json={"name": "Tenant B"}
    )
    tenant_b_id = uuid.UUID(tenant_b_response.json()["id"])

    member_a = await _make_member(db_session, tenant_a_id, "Member A", "0909990001")

    cash_out_a_response = await async_client.post(
        f"/api/tenants/{tenant_a_id}/cash-outs",
        headers=user_a_headers,
        json={
            "paid_by": str(member_a.id),
            "title": "Tenant A Expense",
            "category": "other",
            "line_items": [
                {
                    "description": "Tenant A Expense",
                    "quantity": 1,
                    "unit_price": 100000,
                    "participant_ids": [str(member_a.id)],
                }
            ],
        },
    )
    assert cash_out_a_response.status_code == 201
    cash_out_a_id = cash_out_a_response.json()["id"]

    cash_outs_b = await async_client.get(
        f"/api/tenants/{tenant_b_id}/cash-outs", headers=user_b_headers
    )
    assert cash_outs_b.status_code == 200
    cash_outs_b_data = cash_outs_b.json()
    assert len(cash_outs_b_data["items"]) == 0

    cash_outs_a = await async_client.get(
        f"/api/tenants/{tenant_a_id}/cash-outs", headers=user_a_headers
    )
    assert cash_outs_a.status_code == 200
    cash_outs_a_data = cash_outs_a.json()
    assert len(cash_outs_a_data["items"]) == 1
    assert cash_outs_a_data["items"][0]["id"] == cash_out_a_id


@pytest.mark.asyncio
async def test_transfers_isolated_by_tenant(
    async_client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch,
):
    """Test that transfers in tenant A don't appear in tenant B queries."""
    user_a_token, _ = await _register_and_get_token(
        async_client,
        monkeypatch,
        email="owner-a@example.com",
        password="Pass123!",
        name="Owner A",
        phone="0901111111",
    )
    user_a_headers = {"Authorization": f"Bearer {user_a_token}"}

    user_b_token, _ = await _register_and_get_token(
        async_client,
        monkeypatch,
        email="owner-b@example.com",
        password="Pass123!",
        name="Owner B",
        phone="0902222222",
    )
    user_b_headers = {"Authorization": f"Bearer {user_b_token}"}

    tenant_a_response = await async_client.post(
        "/api/tenants", headers=user_a_headers, json={"name": "Tenant A"}
    )
    tenant_a_id = uuid.UUID(tenant_a_response.json()["id"])

    tenant_b_response = await async_client.post(
        "/api/tenants", headers=user_b_headers, json={"name": "Tenant B"}
    )
    tenant_b_id = uuid.UUID(tenant_b_response.json()["id"])

    member_a = await _make_member(db_session, tenant_a_id, "Member A", "0909990001")
    member_a2 = await _make_member(db_session, tenant_a_id, "Member A2", "0903333333")

    # Seed the row directly: the member-facing create endpoint is gone (all
    # money flows through invoices); tenant scoping of reads is the subject.
    from courtpay.services.transfers.service import TransferService

    transfer_a = await TransferService(db_session).create(
        tenant_id=tenant_a_id,
        cash_out_id=None,
        from_id=member_a.id,
        to_id=member_a2.id,
        amount=50000,
        created_by=member_a.id,
        status="pending",
    )
    transfer_a_id = str(transfer_a.id)

    transfers_b = await async_client.get(
        f"/api/transfers/{tenant_b_id}", headers=user_b_headers
    )
    assert transfers_b.status_code == 200
    transfers_b_data = transfers_b.json()
    assert len(transfers_b_data["items"]) == 0

    transfers_a = await async_client.get(
        f"/api/transfers/{tenant_a_id}", headers=user_a_headers
    )
    assert transfers_a.status_code == 200
    transfers_a_data = transfers_a.json()
    assert len(transfers_a_data["items"]) == 1
    assert transfers_a_data["items"][0]["id"] == transfer_a_id
