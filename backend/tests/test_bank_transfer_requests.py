import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.transfer import Transfer
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.shared.repository import SQLAlchemyRepository


async def _register_user(async_client, monkeypatch, email: str, name: str) -> tuple[str, str]:
    from tests.conftest import register_user_via_api

    body = await register_user_via_api(
        async_client,
        email=email,
        name=name,
        password="SecurePass123!",  # pragma: allowlist secret
        monkeypatch=monkeypatch,
    )
    return body["token"], body["user_id"]


async def _create_pending_bank_transfer(
    db_session,
    *,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    amount: int,
) -> Transfer:
    from courtpay.services.transfers.service import TransferService
    return await TransferService(db_session).create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=amount,
        created_by=from_member_id,
        status="pending",
    )


async def _set_transfer_partially_paid(
    db_session,
    transfer: Transfer,
    paid_amount: int,
) -> Transfer:
    transfer.status = "partially_paid"
    transfer.paid_amount = paid_amount
    await db_session.flush()
    await db_session.refresh(transfer)
    return transfer


@pytest.mark.asyncio
async def test_create_bank_qr_returns_qr_payload(async_client, db_session, monkeypatch):
    sender_token, _ = await _register_user(async_client, monkeypatch, email="sender@example.com", name="Sender")
    receiver_token, _ = await _register_user(async_client, monkeypatch, email="receiver@example.com", name="Receiver")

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
            "momo_link": "https://nhantien.momo.vn/0912345678",
        },
    )
    assert bank_response.status_code == 200

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    tenant_id = uuid.UUID(tenant["id"])
    members = await member_repo.get_all(tenant_id=tenant_id)
    receiver_member = next(member for member in members if member.role == "member")
    sender_member = next(member for member in members if member.role == "owner")

    transfer = await _create_pending_bank_transfer(
        db_session,
        tenant_id=tenant_id,
        from_member_id=sender_member.id,
        to_member_id=receiver_member.id,
        amount=120000,
    )

    response = await async_client.post(
        f"/api/tenants/{tenant['id']}/payments/bank-transfer-requests",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"transfer_id": str(transfer.id)},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["transfer_id"]
    assert data["amount"] == 120000
    assert data["status"] == "pending"
    assert data["bank_bin"] == "970422"
    assert data["bank_account_number"] == "0123456789"
    assert data["bank_account_name"] == "RECEIVER"
    assert data["bank_name"] == "MBBank"
    assert data["from_member_name"] == "Sender"
    assert data["to_member_name"] == "Receiver"
    # The launcher addresses the beneficiary by bank code, not BIN.
    assert data["bank_code"] == "mb"
    assert data["momo_link"] == "https://nhantien.momo.vn/0912345678"
    assert data["transfer_content"]
    assert data["transfer_content"].startswith("BM")
    assert data["transfer_content"].endswith(data["transfer_id"].replace("-", "").upper())
    assert data["qr_payload"]

    transfer_repo = SQLAlchemyRepository(Transfer, db_session)
    stored_transfer = await transfer_repo.get_by_id(transfer.id)
    assert stored_transfer is not None
    assert stored_transfer.status == "pending"
    assert stored_transfer.settlement_method == "manual"


@pytest.mark.asyncio
async def test_get_transfer_status(async_client, db_session, monkeypatch):
    sender_token, _ = await _register_user(async_client, monkeypatch, email="qr-status-sender@example.com", name="QR Sender")
    receiver_token, _ = await _register_user(async_client, monkeypatch, email="qr-status-receiver@example.com", name="QR Receiver")

    tenant_response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"name": "QR Status Club"},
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
            "bank_account_name": "QR STATUS RECEIVER",
        },
    )
    assert bank_response.status_code == 200

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    tenant_id = uuid.UUID(tenant["id"])
    members = await member_repo.get_all(tenant_id=tenant_id)
    receiver_member = next(member for member in members if member.role == "member")
    sender_member = next(member for member in members if member.role == "owner")

    transfer = await _create_pending_bank_transfer(
        db_session,
        tenant_id=tenant_id,
        from_member_id=sender_member.id,
        to_member_id=receiver_member.id,
        amount=100000,
    )

    response = await async_client.post(
        f"/api/tenants/{tenant['id']}/payments/bank-transfer-requests",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"transfer_id": str(transfer.id)},
    )

    assert response.status_code == 201

    # Get transfer status from transfers endpoint
    transfers_response = await async_client.get(
        f"/api/transfers/{tenant['id']}",
        headers={"Authorization": f"Bearer {sender_token}"},
    )

    assert transfers_response.status_code == 200
    transfers_data = transfers_response.json()
    assert len(transfers_data["items"]) == 1
    transfer_data = transfers_data["items"][0]
    assert transfer_data["id"] == str(transfer.id)
    assert transfer_data["status"] == "pending"


@pytest.mark.asyncio
async def test_create_bank_qr_requires_receiver_bank_config(async_client, db_session, monkeypatch):
    sender_token, _ = await _register_user(async_client, monkeypatch, email="payer@example.com", name="Payer")
    receiver_token, _ = await _register_user(async_client, monkeypatch, email="no-bank@example.com", name="No Bank")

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

    # Skip bank account setup for receiver

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    tenant_id = uuid.UUID(tenant["id"])
    members = await member_repo.get_all(tenant_id=tenant_id)
    receiver_member = next(member for member in members if member.role == "member")
    sender_member = next(member for member in members if member.role == "owner")

    transfer = await _create_pending_bank_transfer(
        db_session,
        tenant_id=tenant_id,
        from_member_id=sender_member.id,
        to_member_id=receiver_member.id,
        amount=90000,
    )

    response = await async_client.post(
        f"/api/tenants/{tenant['id']}/payments/bank-transfer-requests",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"transfer_id": str(transfer.id)},
    )

    assert response.status_code == 400
    assert "bank transfer" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_create_bank_qr_rejects_member_from_another_tenant(async_client, db_session, monkeypatch):
    sender_token, _ = await _register_user(async_client, monkeypatch, email="tenant-a@example.com", name="Tenant A")
    receiver_token, _ = await _register_user(async_client, monkeypatch, email="tenant-b@example.com", name="Tenant B")

    tenant_a_response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"name": "Tenant A"},
    )
    tenant_a = tenant_a_response.json()

    tenant_b_response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {receiver_token}"},
        json={"name": "Tenant B"},
    )
    tenant_b = tenant_b_response.json()

    # Create extra member in tenant B (direct DB write — ghost deprecation
    # removed the POST /api/tenants/{id}/members endpoint).
    from courtpay.models.tenant_member import TenantMember
    extra_member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=uuid.UUID(tenant_b["id"]),
        user_id=uuid.uuid4(),
        name="Ghost Debtor",
        phone="0911222333",
        balance=0,
        role="member",
    )
    db_session.add(extra_member)
    await db_session.flush()
    extra_member_id = extra_member.id

    # Set up bank account for tenant B's owner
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

    # Get tenant B owner's member ID
    members_response = await async_client.get(
        f"/api/tenants/{tenant_b['id']}/members",
        headers={"Authorization": f"Bearer {receiver_token}"},
    )
    members_data = members_response.json()["items"]
    owner_member_id = next(m["id"] for m in members_data if m["role"] == "owner")

    transfer = await _create_pending_bank_transfer(
        db_session,
        tenant_id=uuid.UUID(tenant_b["id"]),
        from_member_id=extra_member_id,
        to_member_id=uuid.UUID(owner_member_id),
        amount=50000,
    )

    response = await async_client.post(
        f"/api/tenants/{tenant_a['id']}/payments/bank-transfer-requests",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"transfer_id": str(transfer.id)},
    )

    assert response.status_code == 404
    assert "transfer not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_create_bank_qr_for_partially_paid_uses_remaining_amount(
    async_client, db_session, monkeypatch
):
    """Partially_paid transfers must generate a QR for the remaining amount, not the full amount."""
    sender_token, _ = await _register_user(async_client, monkeypatch, email="partial-sender@example.com", name="Partial Sender")
    receiver_token, _ = await _register_user(async_client, monkeypatch, email="partial-receiver@example.com", name="Partial Receiver")

    tenant_response = await async_client.post(
        "/api/tenants",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"name": "Partial Club"},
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
            "momo_link": "https://nhantien.momo.vn/0912345678",
        },
    )
    assert bank_response.status_code == 200

    member_repo = SQLAlchemyRepository(TenantMember, db_session)
    tenant_id = uuid.UUID(tenant["id"])
    members = await member_repo.get_all(tenant_id=tenant_id)
    receiver_member = next(member for member in members if member.role == "member")
    sender_member = next(member for member in members if member.role == "owner")

    transfer = await _create_pending_bank_transfer(
        db_session,
        tenant_id=tenant_id,
        from_member_id=sender_member.id,
        to_member_id=receiver_member.id,
        amount=200000,
    )
    await _set_transfer_partially_paid(db_session, transfer, paid_amount=70000)

    response = await async_client.post(
        f"/api/tenants/{tenant['id']}/payments/bank-transfer-requests",
        headers={"Authorization": f"Bearer {sender_token}"},
        json={"transfer_id": str(transfer.id)},
    )

    assert response.status_code == 201
    data = response.json()
    # Original amount stays the same in the response, but remaining/QR encode the leftover.
    assert data["amount"] == 200000
    assert data["paid_amount"] == 70000
    assert data["remaining_amount"] == 130000
    assert data["status"] == "partially_paid"
    # VietQR EMV payload always carries the numeric amount, so the QR encodes 130000.
    assert "130000" in data["qr_payload"]
