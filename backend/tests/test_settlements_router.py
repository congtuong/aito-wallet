"""Tests for settlement router — TDD RED→GREEN→REFACTOR.

Covers:
- GET /settlements/simplified
- POST /settlements/bulk-create (self + tenant scope + auth)
"""

import uuid
from datetime import datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.models.user import User


# --- Helpers ---


async def _create_user(db: AsyncSession, email: str, name: str) -> User:
    user = User(
        id=uuid.uuid4(),
        name=name,
        email=email,
        password_hash="hashed", # pragma: allowlist secret
    )
    db.add(user)
    await db.flush()
    return user


async def _create_tenant_and_member(
    db: AsyncSession,
    user: User,
    role: str = "member",
) -> tuple[Tenant, TenantMember]:
    tenant = Tenant(id=uuid.uuid4(), name="Test", invite_code=str(uuid.uuid4())[:8])
    db.add(tenant)
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        user_id=user.id,
        name=user.name,
        role=role,
    )
    db.add(member)
    await db.flush()
    return tenant, member


async def _create_pending_transfer(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    amount: int,
) -> Transfer:
    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        amount=amount,
        description="test",
        created_by=from_member_id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db.add(transfer)
    await db.flush()
    return transfer


def _token_for(user: User) -> str:
    from courtpay.auth.jwt import create_token

    return create_token(str(user.id))


def _auth_headers(user: User) -> dict:
    return {"Authorization": f"Bearer {_token_for(user)}"}


# --- GET /settlements/simplified ---


@pytest.mark.asyncio
async def test_get_simplified_debts(async_client: AsyncClient, db_session: AsyncSession):
    """Should return pairwise net debts for the tenant."""
    user = await _create_user(db_session, "a@example.com", "Alice")
    tenant, member_a = await _create_tenant_and_member(db_session, user, role="admin")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", role="member"
    )
    member_c = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Charlie", role="member"
    )
    db_session.add_all([member_b, member_c])
    await db_session.flush()

    # A->B 50k, B->A 30k, B->C 20k
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_a.id, 30_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_c.id, 20_000)
    await db_session.commit()

    response = await async_client.get(
        f"/api/tenants/{tenant.id}/settlements/simplified",
        headers=_auth_headers(user),
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    amounts = {(d["from_member_id"], d["to_member_id"]): d["net_amount"] for d in data}
    assert amounts[(str(member_a.id), str(member_b.id))] == 20_000
    assert amounts[(str(member_b.id), str(member_c.id))] == 20_000


@pytest.mark.asyncio
async def test_get_simplified_debts_empty(async_client: AsyncClient, db_session: AsyncSession):
    """Should return empty list when no pending debts."""
    user = await _create_user(db_session, "b@example.com", "Bob")
    tenant, _ = await _create_tenant_and_member(db_session, user, role="admin")
    await db_session.commit()

    response = await async_client.get(
        f"/api/tenants/{tenant.id}/settlements/simplified",
        headers=_auth_headers(user),
    )

    assert response.status_code == 200
    assert response.json() == []


# --- POST /settlements/bulk-create ---


@pytest.mark.asyncio
async def test_bulk_create_self_scope(async_client: AsyncClient, db_session: AsyncSession):
    """Self scope: only create batches where current member is debtor."""
    user_a = await _create_user(db_session, "a2@example.com", "Alice")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", role="member"
    )
    member_c = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Charlie", role="member"
    )
    db_session.add_all([member_b, member_c])
    await db_session.flush()

    # A->B 50k, B->A 30k, B->C 20k
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_a.id, 30_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_c.id, 20_000)
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/bulk-create",
        headers=_auth_headers(user_a),
        json={"scope": "self"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["batch"]["from_member_id"] == str(member_a.id)
    assert data[0]["batch"]["to_member_id"] == str(member_b.id)
    assert data[0]["batch"]["total_amount"] == 20_000


@pytest.mark.asyncio
async def test_bulk_create_tenant_scope_admin(async_client: AsyncClient, db_session: AsyncSession):
    """Tenant scope as admin: create all net settlement batches."""
    user_a = await _create_user(db_session, "admin@example.com", "Admin")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="admin")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", role="member"
    )
    member_c = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Charlie", role="member"
    )
    db_session.add_all([member_b, member_c])
    await db_session.flush()

    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 50_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_a.id, 30_000)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_c.id, 20_000)
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/bulk-create",
        headers=_auth_headers(user_a),
        json={"scope": "tenant"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2


@pytest.mark.asyncio
async def test_bulk_create_tenant_scope_forbidden(async_client: AsyncClient, db_session: AsyncSession):
    """Tenant scope as non-admin should return 403."""
    user_a = await _create_user(db_session, "member@example.com", "Member")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/bulk-create",
        headers=_auth_headers(user_a),
        json={"scope": "tenant"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_bulk_create_invalid_scope(async_client: AsyncClient, db_session: AsyncSession):
    """Invalid scope should return 400."""
    user = await _create_user(db_session, "u@example.com", "User")
    tenant, _ = await _create_tenant_and_member(db_session, user, role="admin")
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/bulk-create",
        headers=_auth_headers(user),
        json={"scope": "invalid"},
    )

    assert response.status_code == 400


# --- POST /settlements (single) — direction + admin override ---


@pytest.mark.asyncio
async def test_post_settlements_debtor_succeeds(async_client: AsyncClient, db_session: AsyncSession):
    """Debtor clicks settle: no from_member_id needed, success (200 with QR)."""
    user_a = await _create_user(db_session, "debtor@example.com", "Debtor")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Creditor", role="member"
    )
    db_session.add(member_b)
    await db_session.flush()
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 50_000)
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json={"to_member_id": str(member_b.id)},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["batch"]["from_member_id"] == str(member_a.id)
    assert data["batch"]["to_member_id"] == str(member_b.id)
    assert data["batch"]["total_amount"] == 50_000


@pytest.mark.asyncio
async def test_post_settlements_non_debtor_400(async_client: AsyncClient, db_session: AsyncSession):
    """Creditor clicks settle without from_member_id: 400 (no transfers from me)."""
    user_a = await _create_user(db_session, "creditor@example.com", "Creditor")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Debtor", role="member"
    )
    db_session.add(member_b)
    await db_session.flush()
    # B owes A (not A owes B)
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_a.id, 50_000)
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json={"to_member_id": str(member_b.id)},
    )

    assert response.status_code == 400
    assert "No pending debts to settle" in response.text


@pytest.mark.asyncio
async def test_post_settlements_admin_with_from_member_id_succeeds(
    async_client: AsyncClient, db_session: AsyncSession
):
    """Admin creates settlement for another debtor: must pass from_member_id, success."""
    admin_user = await _create_user(db_session, "admin2@example.com", "Admin2")
    tenant, _ = await _create_tenant_and_member(db_session, admin_user, role="admin")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="DebtorB", role="member"
    )
    member_c = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="CreditorC", role="member"
    )
    db_session.add_all([member_b, member_c])
    await db_session.flush()
    await _create_pending_transfer(db_session, tenant.id, member_b.id, member_c.id, 30_000)
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(admin_user),
        json={
            "to_member_id": str(member_c.id),
            "from_member_id": str(member_b.id),
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["batch"]["from_member_id"] == str(member_b.id)
    assert data["batch"]["to_member_id"] == str(member_c.id)
    assert data["batch"]["total_amount"] == 30_000


@pytest.mark.asyncio
async def test_post_settlements_member_with_from_member_id_forbidden(
    async_client: AsyncClient, db_session: AsyncSession
):
    """Non-admin member passing from_member_id for another debtor: 403."""
    user_a = await _create_user(db_session, "u3@example.com", "UserA")
    tenant, _ = await _create_tenant_and_member(db_session, user_a, role="member")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="B", role="member"
    )
    member_c = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="C", role="member"
    )
    db_session.add_all([member_b, member_c])
    await db_session.flush()
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json={
            "to_member_id": str(member_c.id),
            "from_member_id": str(member_b.id),
        },
    )

    assert response.status_code == 403


# --- POST /settlements/{batch_id}/confirm — payment application ---


async def _create_batch_with_transfer(
    db: AsyncSession, debtor_user: User, debtor_member: TenantMember, creditor_member: TenantMember,
    amount: int, tenant_id: uuid.UUID,
) -> uuid.UUID:
    """Helper: create batch via POST /settlements and return batch_id."""
    await _create_pending_transfer(db, tenant_id, debtor_member.id, creditor_member.id, amount)
    await db.commit()
    return debtor_member.id, creditor_member.id


@pytest.mark.asyncio
async def test_confirm_full_payment_marks_batch_paid(async_client: AsyncClient, db_session: AsyncSession):
    """Creditor confirms full payment → batch status=paid, transfers completed."""
    user_a = await _create_user(db_session, "deb@example.com", "Debtor")
    user_b = await _create_user(db_session, "cred@example.com", "Creditor")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, user_id=user_b.id, name="Creditor", role="member"
    )
    db_session.add(member_b)
    await db_session.flush()
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 100_000)
    await db_session.commit()

    # Create batch
    create_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json={"to_member_id": str(member_b.id)},
    )
    assert create_resp.status_code == 200
    batch_id = create_resp.json()["batch"]["id"]

    # Creditor confirms full
    confirm_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}/confirm",
        headers=_auth_headers(user_b),
        json={"paid_amount": 100_000},
    )
    assert confirm_resp.status_code == 200
    data = confirm_resp.json()
    assert data["status"] == "paid"
    assert data["paid_amount"] == 100_000
    assert data["remaining_amount"] == 0
    assert data["transfer_count"] == 0


@pytest.mark.asyncio
async def test_confirm_partial_payment_keeps_batch_pending(async_client: AsyncClient, db_session: AsyncSession):
    """Creditor confirms partial → batch stays pending, total reduced."""
    user_a = await _create_user(db_session, "deb2@example.com", "Debtor2")
    user_b = await _create_user(db_session, "cred2@example.com", "Creditor2")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, user_id=user_b.id, name="Creditor2", role="member"
    )
    db_session.add(member_b)
    await db_session.flush()
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 100_000)
    await db_session.commit()

    create_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json={"to_member_id": str(member_b.id)},
    )
    assert create_resp.status_code == 200
    batch_id = create_resp.json()["batch"]["id"]

    confirm_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}/confirm",
        headers=_auth_headers(user_b),
        json={"paid_amount": 30_000},
    )
    assert confirm_resp.status_code == 200
    data = confirm_resp.json()
    assert data["status"] == "pending"
    assert data["paid_amount"] == 30_000
    assert data["remaining_amount"] == 70_000


@pytest.mark.asyncio
async def test_confirm_zero_amount_rejected(async_client: AsyncClient, db_session: AsyncSession):
    """paid_amount=0 returns 400."""
    user_a = await _create_user(db_session, "deb3@example.com", "D3")
    user_b = await _create_user(db_session, "cred3@example.com", "C3")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")
    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, user_id=user_b.id, name="C3", role="member"
    )
    db_session.add(member_b)
    await db_session.flush()
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 50_000)
    await db_session.commit()

    create_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json={"to_member_id": str(member_b.id)},
    )
    batch_id = create_resp.json()["batch"]["id"]

    confirm_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}/confirm",
        headers=_auth_headers(user_b),
        json={"paid_amount": 0},
    )
    assert confirm_resp.status_code == 400


@pytest.mark.asyncio
async def test_confirm_admin_can_confirm(async_client: AsyncClient, db_session: AsyncSession):
    """Admin can confirm on behalf of creditor."""
    admin_user = await _create_user(db_session, "adm3@example.com", "Admin3")
    user_b = await _create_user(db_session, "c4@example.com", "C4")
    user_a = await _create_user(db_session, "d4@example.com", "D4")
    tenant, _ = await _create_tenant_and_member(db_session, admin_user, role="admin")

    member_a = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, user_id=user_a.id, name="D4", role="member"
    )
    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, user_id=user_b.id, name="C4", role="member"
    )
    db_session.add_all([member_a, member_b])
    await db_session.flush()
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 80_000)
    await db_session.commit()

    create_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json={"to_member_id": str(member_b.id)},
    )
    batch_id = create_resp.json()["batch"]["id"]

    confirm_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}/confirm",
        headers=_auth_headers(admin_user),
        json={"paid_amount": 80_000},
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["status"] == "paid"


@pytest.mark.asyncio
async def test_replayed_partial_confirm_with_same_key_applies_once(
    async_client: AsyncClient, db_session: AsyncSession
):
    """A retried confirm carries the same key: it must not consume more debt."""
    user_a = await _create_user(db_session, "deb3@example.com", "Debtor3")
    user_b = await _create_user(db_session, "cred3@example.com", "Creditor3")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")

    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, user_id=user_b.id, name="Creditor", role="member"
    )
    db_session.add(member_b)
    await db_session.flush()
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 100_000)
    await db_session.commit()

    create_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json={"to_member_id": str(member_b.id)},
    )
    batch_id = create_resp.json()["batch"]["id"]

    headers = {**_auth_headers(user_b), "Idempotency-Key": "confirm-replay-1"}
    first = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}/confirm",
        headers=headers,
        json={"paid_amount": 40_000},
    )
    replay = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}/confirm",
        headers=headers,
        json={"paid_amount": 40_000},
    )

    assert first.status_code == 200
    assert replay.status_code == 200
    assert first.json()["paid_amount"] == 40_000
    assert replay.json()["paid_amount"] == 40_000
    assert replay.json()["remaining_amount"] == 60_000


@pytest.mark.asyncio
async def test_get_batch_qr_uses_remaining_after_partial_payment(
    async_client: AsyncClient, db_session: AsyncSession
):
    """After a partial payment, GET batch returns QR with remaining amount, not stale total."""
    user_a = await _create_user(db_session, "deb5@example.com", "D5")
    user_b = await _create_user(db_session, "cred5@example.com", "C5")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a, role="member")
    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, user_id=user_b.id, name="C5", role="member"
    )
    db_session.add(member_b)
    await db_session.flush()
    # Two transfers
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 60_000)
    await _create_pending_transfer(db_session, tenant.id, member_a.id, member_b.id, 40_000)
    await db_session.commit()

    create_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json={"to_member_id": str(member_b.id)},
    )
    assert create_resp.status_code == 200
    batch_id = create_resp.json()["batch"]["id"]

    # Creditor confirms partial 30k
    confirm_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}/confirm",
        headers=_auth_headers(user_b),
        json={"paid_amount": 30_000},
    )
    assert confirm_resp.status_code == 200

    # GET batch — partial payment reduces remaining_amount correctly
    get_resp = await async_client.get(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}",
        headers=_auth_headers(user_a),
    )
    assert get_resp.status_code == 200
    data = get_resp.json()
    # FIFO: 30k applied to first transfer (60k → partially_paid, remaining 30k).
    # Second transfer (40k) untouched. Total remaining = 30k + 40k = 70k.
    assert data["batch"]["paid_amount"] == 30_000
    assert data["batch"]["remaining_amount"] == 70_000
    assert data["batch"]["status"] == "pending"


@pytest.mark.asyncio
async def test_get_batch_qr_amount_matches_remaining(
    async_client: AsyncClient, db_session: AsyncSession
):
    """QR amount must equal batch.remaining_amount, not stale batch.total_amount.

    Simulates a transfer being partially paid outside the batch flow (e.g. direct
    transfer payment), so batch.total_amount is stale while transfer.remaining_amount
    reflects the real outstanding sum. The QR must use the live sum.
    """
    from courtpay.models.bank_config import BankConfig

    user_a = await _create_user(db_session, "deb6@example.com", "D6")
    user_b = await _create_user(db_session, "cred6@example.com", "C6")
    user_c = await _create_user(db_session, "admin6@example.com", "Admin6")
    tenant, _ = await _create_tenant_and_member(db_session, user_c, role="admin")

    # Add a tenant default bank config so QR is generated
    bank = BankConfig(
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        bank_bin="970436",
        bank_name="Vietcombank",
        bank_short_name="VCB",
        bank_account_number="1234567890",
        bank_account_name="CREDITOR",
        is_default=True,
        label="Default",
    )
    db_session.add(bank)

    member_a = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, user_id=user_a.id, name="D6", role="member"
    )
    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, user_id=user_b.id, name="C6", role="member"
    )
    db_session.add_all([member_a, member_b])
    await db_session.flush()
    transfer = await _create_pending_transfer(
        db_session, tenant.id, member_a.id, member_b.id, 100_000
    )
    await db_session.commit()

    # Create batch (total_amount=100_000)
    create_resp = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json={"to_member_id": str(member_b.id)},
    )
    assert create_resp.status_code == 200
    batch_id = create_resp.json()["batch"]["id"]

    # Simulate: a partial payment happens DIRECTLY to the transfer (not via batch).
    # The batch's total_amount is NOT updated.
    transfer.paid_amount = 25_000
    transfer.status = "partially_paid"
    await db_session.commit()

    # GET batch — qr_payload should encode 75_000 (actual remaining), not 100_000 (stale)
    get_resp = await async_client.get(
        f"/api/tenants/{tenant.id}/settlements/{batch_id}?scope=tenant",
        headers=_auth_headers(user_c),
    )
    assert get_resp.status_code == 200
    data = get_resp.json()
    assert data["batch"]["remaining_amount"] == 75_000
    assert data["qr_payload"] is not None, "qr_payload missing — bank config not picked up"
    # Parse amount from VietQR EMV payload: after currency "5303704" comes "54<len><amount>"
    # Use exact-length capture so greedy \d+ doesn't bleed into next tag.
    import re
    m = re.search(r"5303704\d*54(\d{2})(\d{1,15})", data["qr_payload"])
    assert m, f"amount field not found in qr_payload: {data['qr_payload']}"
    qr_len = int(m.group(1))
    qr_amount = int(m.group(2)[:qr_len])
    assert qr_amount == 75_000, f"QR amount {qr_amount} != remaining 75_000"


# --- POST /settlements — participant authorization ---


async def _add_member(
    db: AsyncSession, tenant_id: uuid.UUID, name: str, role: str = "member"
) -> TenantMember:
    user = await _create_user(db, f"{uuid.uuid4().hex[:6]}@example.com", name)
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        user_id=user.id,
        name=name,
        role=role,
    )
    db.add(member)
    await db.flush()
    return member


@pytest.mark.asyncio
async def test_payee_can_create_settlement_for_debtor(
    async_client: AsyncClient, db_session: AsyncSession
):
    """The creditor may generate the settlement QR for the person who owes them."""
    creditor_user = await _create_user(db_session, "creditor@example.com", "Alice")
    tenant, creditor = await _create_tenant_and_member(
        db_session, creditor_user, role="member"
    )
    debtor = await _add_member(db_session, tenant.id, "Bob")
    await _create_pending_transfer(
        db_session, tenant.id, debtor.id, creditor.id, 50_000
    )
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(creditor_user),
        json={"from_member_id": str(debtor.id), "to_member_id": str(creditor.id)},
    )

    assert response.status_code == 200, response.text
    batch = response.json()["batch"]
    assert batch["from_member_id"] == str(debtor.id)
    assert batch["to_member_id"] == str(creditor.id)


@pytest.mark.asyncio
async def test_unrelated_member_cannot_create_settlement_for_others(
    async_client: AsyncClient, db_session: AsyncSession
):
    """A bystander still needs admin rights to create someone else's settlement."""
    outsider_user = await _create_user(db_session, "outsider@example.com", "Cara")
    tenant, _outsider = await _create_tenant_and_member(
        db_session, outsider_user, role="member"
    )
    creditor = await _add_member(db_session, tenant.id, "Alice")
    debtor = await _add_member(db_session, tenant.id, "Bob")
    await _create_pending_transfer(
        db_session, tenant.id, debtor.id, creditor.id, 50_000
    )
    await db_session.commit()

    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(outsider_user),
        json={"from_member_id": str(debtor.id), "to_member_id": str(creditor.id)},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_net_settlement_request_collapses_both_directions(
    async_client: AsyncClient, db_session: AsyncSession
):
    """A 60k receivable and a 20k payable produce one 40k QR, not two."""
    user_a = await _create_user(db_session, "net-a@example.com", "Alice")
    tenant, member_a = await _create_tenant_and_member(db_session, user_a)
    member_b = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", role="member"
    )
    db_session.add(member_b)
    await db_session.flush()

    await _create_pending_transfer(
        db_session, tenant.id, member_b.id, member_a.id, 60_000
    )
    await _create_pending_transfer(
        db_session, tenant.id, member_a.id, member_b.id, 20_000
    )
    await db_session.commit()

    payload = {
        "to_member_id": str(member_a.id),
        "from_member_id": str(member_b.id),
        "net": True,
    }
    response = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json=payload,
    )
    assert response.status_code == 200
    batch = response.json()["batch"]
    assert batch["from_member_id"] == str(member_b.id)
    assert batch["to_member_id"] == str(member_a.id)
    assert batch["total_amount"] == 40_000

    again = await async_client.post(
        f"/api/tenants/{tenant.id}/settlements",
        headers=_auth_headers(user_a),
        json=payload,
    )
    assert again.status_code == 200
    assert again.json()["batch"]["id"] == batch["id"]
