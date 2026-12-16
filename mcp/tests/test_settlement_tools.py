"""Tests for settlement_tools handling of partially_paid transfers."""
import uuid

import pytest
import pytest_asyncio

from courtpay_mcp.models.cash_out import CashOut
from courtpay_mcp.models.tenant import Tenant
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.models.user import User
from courtpay_mcp.tenant_context import member_id_var, tenant_id_var
from courtpay_mcp.tools import settlement_tools


# ── Fixtures ─────────────────────────────────────────────────────────────────


@pytest_asyncio.fixture
async def tenant(db_session):
    t = Tenant(name="Partial Club", invite_code="PARTIAL1")
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def payer(db_session, tenant):
    m = TenantMember(tenant_id=tenant.id, name="Payer", balance=0, role="member")
    db_session.add(m)
    await db_session.flush()
    return m


@pytest_asyncio.fixture
async def receiver(db_session, tenant):
    u = User(
        email="recv@example.com",
        password_hash="hash",
        name="Receiver",
        bank_bin="970422",
        bank_account_number="0123456789",
        bank_account_name="RECV",
    )
    db_session.add(u)
    await db_session.flush()
    m = TenantMember(
        tenant_id=tenant.id,
        user_id=u.id,
        name="Receiver",
        balance=0,
        role="member",
    )
    db_session.add(m)
    await db_session.flush()
    return m


def _set_ctx(tenant_id: uuid.UUID, member_id: uuid.UUID):
    """Bind tenant/member contextvars for the current test task."""
    tenant_tok = tenant_id_var.set(str(tenant_id))
    member_tok = member_id_var.set(str(member_id))
    return tenant_tok, member_tok


def _reset_ctx(tenant_tok, member_tok):
    tenant_id_var.reset(tenant_tok)
    member_id_var.reset(member_tok)


# ── _get_pending_transfers: includes partially_paid ──────────────────────────


@pytest.mark.asyncio
async def test_get_pending_transfers_includes_partially_paid(
    db_session, tenant, payer, receiver,
):
    """Partially_paid transfers still owe the receiver, so they are pending."""
    pending = Transfer(
        tenant_id=tenant.id,
        from_member_id=payer.id,
        to_member_id=receiver.id,
        amount=100000,
        paid_amount=0,
        created_by=payer.id,
        status="pending",
    )
    partial = Transfer(
        tenant_id=tenant.id,
        from_member_id=payer.id,
        to_member_id=receiver.id,
        amount=80000,
        paid_amount=30000,  # remaining 50000
        created_by=payer.id,
        status="partially_paid",
    )
    db_session.add_all([pending, partial])
    await db_session.flush()

    rows = await settlement_tools._get_pending_transfers(
        db_session, tenant.id, payer.id, receiver.id,
    )
    ids = {r.id for r in rows}
    assert pending.id in ids
    assert partial.id in ids
    assert len(rows) == 2


# ── get_my_debts_by_creditor: leftover amount of partially_paid ─────────────


@pytest.mark.asyncio
async def test_get_my_debts_by_creditor_uses_remaining_amount(
    db_session, tenant, payer, receiver,
):
    """Creditor sums use the leftover, not the full amount, of partially_paid."""
    transfer = Transfer(
        tenant_id=tenant.id,
        from_member_id=payer.id,
        to_member_id=receiver.id,
        amount=200000,
        paid_amount=70000,  # remaining 130000
        created_by=payer.id,
        status="partially_paid",
    )
    db_session.add(transfer)
    await db_session.flush()

    tenant_tok, member_tok = _set_ctx(tenant.id, payer.id)
    try:
        result = await settlement_tools.get_my_debts_by_creditor(db_session, str(tenant.id))
    finally:
        _reset_ctx(tenant_tok, member_tok)

    assert result["success"] is True
    creditors = result["data"]["creditors"]
    assert result["data"]["total_remaining"] == 130000
    assert len(creditors) == 1
    # 130000 (remaining), not 200000 (full)
    assert creditors[0]["remaining_amount"] == 130000
    assert creditors[0]["transfer_count"] == 1
    assert creditors[0]["to_member_id"] == str(receiver.id)


# ── get_pairwise_debts: net cancels inside a pair, per-status totals do not ──


@pytest.mark.asyncio
async def test_get_pairwise_debts_nets_both_directions_of_a_pair(
    db_session, tenant, payer, receiver,
):
    """50k forward + 20k reverse must be one 30k pair, not 70k of debt.

    get_open_transfers_by_status still reports both transfers, so the two
    numbers legitimately differ whenever a pair has transfers both ways.
    """
    from courtpay_mcp.tools.transfer_tools import get_open_transfers_by_status

    db_session.add_all([
        Transfer(
            tenant_id=tenant.id, from_member_id=payer.id, to_member_id=receiver.id,
            amount=50000, paid_amount=0, status="pending",
            source="manual", created_by=payer.id,
        ),
        Transfer(
            tenant_id=tenant.id, from_member_id=receiver.id, to_member_id=payer.id,
            amount=20000, paid_amount=0, status="pending",
            source="manual", created_by=receiver.id,
        ),
        # Cancelled money is not a debt.
        Transfer(
            tenant_id=tenant.id, from_member_id=payer.id, to_member_id=receiver.id,
            amount=90000, paid_amount=0, status="cancelled",
            source="manual", created_by=payer.id,
        ),
    ])
    await db_session.flush()

    result = await settlement_tools.get_pairwise_debts(db_session, str(tenant.id))
    data = result["data"]

    assert data["definition"] == "pairwise_net_open_transfers"
    assert len(data["pairs"]) == 1
    pair = data["pairs"][0]
    assert pair["from_member_id"] == str(payer.id)
    assert pair["to_member_id"] == str(receiver.id)
    assert pair["net_amount"] == 30000
    assert data["total_amount"] == 30000

    # Per-transfer view: both open transfers, gross.
    open_status = (await get_open_transfers_by_status(db_session, str(tenant.id)))["data"]
    assert open_status["total_open"] == 70000
    assert open_status["pending"]["count"] == 2


# ── settle_all_debts: batch total uses remaining amount of partially_paid ────


@pytest.mark.asyncio
async def test_settle_all_debts_uses_remaining_for_partially_paid(
    db_session, tenant, payer, receiver,
):
    """A batch containing partially_paid transfers must total their remaining amounts."""
    t1 = Transfer(
        tenant_id=tenant.id,
        from_member_id=payer.id,
        to_member_id=receiver.id,
        amount=150000,
        paid_amount=0,
        created_by=payer.id,
        status="pending",
    )
    t2 = Transfer(
        tenant_id=tenant.id,
        from_member_id=payer.id,
        to_member_id=receiver.id,
        amount=100000,
        paid_amount=40000,  # remaining 60000
        created_by=payer.id,
        status="partially_paid",
    )
    db_session.add_all([t1, t2])
    await db_session.flush()

    tenant_tok, member_tok = _set_ctx(tenant.id, payer.id)
    try:
        result = await settlement_tools.settle_all_debts(
            db_session, str(tenant.id), "Receiver",
        )
    finally:
        _reset_ctx(tenant_tok, member_tok)

    assert result["success"] is True
    data = result["data"]
    # 150000 + 60000 = 210000, not 150000 + 100000 = 250000
    assert data["total_amount"] == 210000
    assert data["transfer_count"] == 2
    assert data["status"] == "pending"
    # QR encodes the remaining total.
    assert "210000" in data["qr_payload"]


# ── _create_net_settlement: includes partially_paid originals ─────────────────


@pytest.mark.asyncio
async def test_net_settlement_marks_partially_paid_originals_as_fully_paid(
    db_session, tenant, payer, receiver,
):
    """Net settlement must mark partially_paid originals as completed + paid_amount=amount."""
    partial = Transfer(
        tenant_id=tenant.id,
        from_member_id=payer.id,
        to_member_id=receiver.id,
        amount=90000,
        paid_amount=20000,  # remaining 70000
        created_by=payer.id,
        status="partially_paid",
    )
    pending = Transfer(
        tenant_id=tenant.id,
        from_member_id=payer.id,
        to_member_id=receiver.id,
        amount=30000,
        paid_amount=0,
        created_by=payer.id,
        status="pending",
    )
    db_session.add_all([partial, pending])
    await db_session.flush()

    batch = await settlement_tools._create_net_settlement(
        db_session, tenant.id, payer.id, receiver.id, 100000, payer.id,
    )
    assert batch is not None
    await db_session.refresh(partial)
    await db_session.refresh(pending)

    # Both originals must be marked as fully paid, not just status-changed.
    assert partial.status == "completed"
    assert partial.paid_amount == partial.amount
    assert partial.completed_at is not None
    assert pending.status == "completed"
    assert pending.paid_amount == pending.amount
    assert pending.completed_at is not None

    # Net batch total comes from the caller (100000), not from the originals' sum.
    assert batch.total_amount == 100000
    assert batch.status == "pending"
