import uuid

import pytest

from app.models.bank_transfer_request import BankTransferRequest
from app.models.tenant_member import TenantMember
from app.shared.repository import SQLAlchemyRepository


async def _register_user(async_client, email: str, name: str) -> tuple[str, str]:
    response = await async_client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "SecurePass123!",
            "name": name,
        },
    )
    assert response.status_code == 200
    data = response.json()
    return data["token"], data["user_id"]


@pytest.mark.asyncio
async def test_create_bank_transfer_request_returns_qr_payload(async_client, db_session):
    sender_token, _ = await _register_user(async_client, "sender@example.com", "Sender")
    receiver_token, _ = await _register_user(
        async_client,
        "receiver@example.com",
        "Receiver",
    )

    tenant_response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"name": "Badminton Club"},
    )
    assert tenant_response.status_code == 201
    tenant = tenant_response.json()

    join_response = await async_client.post(
        "/api/tenants/join",
        headers={"Authorization": f"Bearer {receiver_token}"},
        json={"invite_code": tenant["invite_code"]},
    )
    assert join_response.status_code == 201

    bank_response = await async_client.patch(
        "/api/auth/me/bank-account",
        headers={"Authorization": f"Bearer {receiver_token}"},
        json={
            "bank_bin": "970422",
            "bank_account_number": "0123456789",
            "bank_account_name": "RECEIVER",
        },
    )
    assert bank_response.status_code == 200

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    tenant_id = uuid.UUID(tenant["id"])
    receiver_members = await member_repo.get_all(tenant_id=tenant_id)
    receiver_member = next(member for member in receiver_members if member.role == "member")

    response = await async_client.post(
        f"/api/tenants/{tenant['id']}/payments/bank-transfer-requests",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={
            "receiver_member_id": str(receiver_member.id),
            "amount": 120000,
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["amount"] == 120000
    assert data["status"] == "pending"
    assert data["bank_bin"] == "970422"
    assert data["bank_account_number"] == "0123456789"
    assert data["bank_account_name"] == "RECEIVER"
    assert data["transfer_content"].startswith("BM")
    assert data["transfer_content"].endswith(data["id"].replace("-", "").upper())
    assert data["qr_payload"]

    request_repo = SQLAlchemyRepository(BankTransferRequest, db_session)
    stored_request = await request_repo.get_by_id(uuid.UUID(data["id"]))
    assert stored_request is not None
    assert stored_request.transfer_content == data["transfer_content"]


@pytest.mark.asyncio
async def test_create_bank_transfer_request_requires_receiver_bank_config(
    async_client,
    db_session,
):
    sender_token, _ = await _register_user(async_client, "payer@example.com", "Payer")
    receiver_token, _ = await _register_user(
        async_client,
        "plain-receiver@example.com",
        "Plain Receiver",
    )

    tenant_response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"name": "No Bank Config Club"},
    )
    assert tenant_response.status_code == 201
    tenant = tenant_response.json()

    join_response = await async_client.post(
        "/api/tenants/join",
        headers={"Authorization": f"Bearer {receiver_token}"},
        json={"invite_code": tenant["invite_code"]},
    )
    assert join_response.status_code == 201

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    tenant_id = uuid.UUID(tenant["id"])
    receiver_members = await member_repo.get_all(tenant_id=tenant_id)
    receiver_member = next(member for member in receiver_members if member.role == "member")

    response = await async_client.post(
        f"/api/tenants/{tenant['id']}/payments/bank-transfer-requests",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={
            "receiver_member_id": str(receiver_member.id),
            "amount": 90000,
        },
    )

    assert response.status_code == 400
    assert "bank transfer" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_create_bank_transfer_request_rejects_member_from_another_tenant(
    async_client,
    db_session,
):
    sender_token, _ = await _register_user(async_client, "tenant-a@example.com", "Tenant A")
    receiver_token, _ = await _register_user(
        async_client,
        "tenant-b@example.com",
        "Tenant B",
    )

    tenant_a_response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"name": "Tenant A"},
    )
    assert tenant_a_response.status_code == 201
    tenant_a = tenant_a_response.json()

    tenant_b_response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {receiver_token}"},
        json={"name": "Tenant B"},
    )
    assert tenant_b_response.status_code == 201
    tenant_b = tenant_b_response.json()

    bank_response = await async_client.patch(
        "/api/auth/me/bank-account",
        headers={"Authorization": f"Bearer {receiver_token}"},
        json={
            "bank_bin": "970422",
            "bank_account_number": "987654321",
            "bank_account_name": "TENANT B",
        },
    )
    assert bank_response.status_code == 200

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    other_tenant_members = await member_repo.get_all(tenant_id=uuid.UUID(tenant_b["id"]))
    receiver_member = other_tenant_members[0]

    response = await async_client.post(
        f"/api/tenants/{tenant_a['id']}/payments/bank-transfer-requests",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={
            "receiver_member_id": str(receiver_member.id),
            "amount": 50000,
        },
    )

    assert response.status_code == 404
    assert "receiver member" in response.json()["detail"].lower()
