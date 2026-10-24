import uuid

import pytest
import pytest_asyncio

from courtpay_mcp.models.cash_out import CashOut
from courtpay_mcp.models.tenant import Tenant
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.models.user import User
from courtpay_mcp.tools import payment_tools


# ── Fixtures ─────────────────────────────────────────────────────────────────


@pytest_asyncio.fixture
async def tenant(db_session):
    t = Tenant(name="Test Club", invite_code="PAYTEST")
    db_session.add(t)
    await db_session.flush()
    return t


@pytest_asyncio.fixture
async def paid_user(db_session):
    u = User(
        email="receiver@example.com",
        password_hash="hash",
        name="Receiver",
        bank_bin="970422",
        bank_account_number="0123456789",
        bank_account_name="RECEIVER",
    )
    db_session.add(u)
    await db_session.flush()
    return u


@pytest_asyncio.fixture
async def paid_member(db_session, tenant, paid_user):
    m = TenantMember(
        tenant_id=tenant.id,
        user_id=paid_user.id,
        name="Receiver",
        phone="0999000001",
        balance=0,
        role="member",
    )
    db_session.add(m)
    await db_session.flush()
    return m


@pytest_asyncio.fixture
async def payer_member(db_session, tenant):
    m = TenantMember(
        tenant_id=tenant.id,
        name="Payer",
        phone="0999000002",
        balance=0,
        role="member",
    )
    db_session.add(m)
    await db_session.flush()
    return m


@pytest_asyncio.fixture
async def cash_out(db_session, tenant, paid_member):
    co = CashOut(
        tenant_id=tenant.id,
        created_by=paid_member.id,
        paid_by=paid_member.id,
        title="Court fee",
        category="court",
        total_amount=240000,
        status="open",
    )
    db_session.add(co)
    await db_session.flush()
    return co


@pytest_asyncio.fixture
async def pending_transfer(db_session, tenant, payer_member, paid_member, cash_out):
    t = Transfer(
        tenant_id=tenant.id,
        cash_out_id=cash_out.id,
        from_member_id=payer_member.id,
        to_member_id=paid_member.id,
        amount=120000,
        description="Settlement",
        created_by=payer_member.id,
        status="pending",
    )
    db_session.add(t)
    await db_session.flush()
    return t


# ── generate_bank_transfer_qr ────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_generate_qr_returns_emv_string(db_session, tenant, pending_transfer):
    result = await payment_tools.generate_bank_transfer_qr(
        db_session, str(tenant.id), str(pending_transfer.id),
    )

    assert result["success"] is True
    data = result["data"]
    assert data["transfer_id"] == str(pending_transfer.id)
    assert data["amount"] == 120000
    assert data["bank_bin"] == "970422"
    assert data["bank_account_number"] == "0123456789"
    assert data["bank_account_name"] == "RECEIVER"
    assert data["bank_name"] == "MBBank"
    assert data["transfer_content"].startswith("BM")
    # EMV string, not URL
    assert data["qr_payload"].startswith("000201")
    assert "vietqr.io" not in data["qr_payload"]


@pytest.mark.asyncio
async def test_generate_qr_fails_for_wrong_tenant(db_session, pending_transfer):
    wrong_tenant_id = str(uuid.uuid4())
    result = await payment_tools.generate_bank_transfer_qr(
        db_session, wrong_tenant_id, str(pending_transfer.id),
    )
    assert result["success"] is False
    assert "not found" in result["message"].lower()


@pytest.mark.asyncio
async def test_generate_qr_fails_for_non_pending(db_session, tenant, pending_transfer):
    pending_transfer.status = "completed"
    await db_session.flush()

    result = await payment_tools.generate_bank_transfer_qr(
        db_session, str(tenant.id), str(pending_transfer.id),
    )
    assert result["success"] is False
    assert "completed" in result["message"]


@pytest.mark.asyncio
async def test_generate_qr_fails_no_bank_config(db_session, tenant, cash_out, payer_member, paid_member):
    paid_member.user_id = None
    await db_session.flush()

    t = Transfer(
        tenant_id=tenant.id,
        cash_out_id=cash_out.id,
        from_member_id=payer_member.id,
        to_member_id=paid_member.id,
        amount=50000,
        created_by=payer_member.id,
        status="pending",
    )
    db_session.add(t)
    await db_session.flush()

    result = await payment_tools.generate_bank_transfer_qr(
        db_session, str(tenant.id), str(t.id),
    )
    assert result["success"] is False
    assert "user" in result["message"].lower()


# ── request_payment_review ───────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_request_review_changes_to_progressing(db_session, tenant, pending_transfer, payer_member):
    result = await payment_tools.request_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(payer_member.id),
    )
    assert result["success"] is True
    assert result["data"]["status"] == "progressing"


@pytest.mark.asyncio
async def test_request_review_fails_for_non_pending(db_session, tenant, pending_transfer, payer_member):
    pending_transfer.status = "completed"
    await db_session.flush()

    result = await payment_tools.request_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(payer_member.id),
    )
    assert result["success"] is False


@pytest.mark.asyncio
async def test_request_review_fails_for_wrong_member(db_session, tenant, pending_transfer, paid_member):
    """Only the payer can request review — receiver should be denied."""
    result = await payment_tools.request_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(paid_member.id),
    )
    assert result["success"] is False
    assert "access denied" in result["message"].lower()


# ── approve_payment_review ───────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_approve_changes_to_completed(db_session, tenant, pending_transfer, payer_member, paid_member):
    # First request review (as payer)
    await payment_tools.request_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(payer_member.id),
    )

    # Then approve (as receiver)
    result = await payment_tools.approve_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(paid_member.id),
    )
    assert result["success"] is True
    assert result["data"]["status"] == "completed"


@pytest.mark.asyncio
async def test_approve_fails_for_pending(db_session, tenant, pending_transfer, paid_member):
    # Skip review step — still pending
    result = await payment_tools.approve_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(paid_member.id),
    )
    assert result["success"] is False
    assert "progressing" in result["message"]


@pytest.mark.asyncio
async def test_approve_fails_for_wrong_member(db_session, tenant, pending_transfer, payer_member):
    """Only the receiver can approve — payer should be denied."""
    # First move to progressing
    await payment_tools.request_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(payer_member.id),
    )

    # Payer tries to approve own payment
    result = await payment_tools.approve_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(payer_member.id),
    )
    assert result["success"] is False
    assert "access denied" in result["message"].lower()


# ── reject_payment_review ────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_reject_changes_to_rejected(db_session, tenant, pending_transfer, payer_member, paid_member):
    await payment_tools.request_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(payer_member.id),
    )

    result = await payment_tools.reject_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(paid_member.id),
    )
    assert result["success"] is True
    assert result["data"]["status"] == "rejected"


@pytest.mark.asyncio
async def test_reject_fails_for_pending(db_session, tenant, pending_transfer, paid_member):
    result = await payment_tools.reject_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(paid_member.id),
    )
    assert result["success"] is False


@pytest.mark.asyncio
async def test_reject_fails_for_wrong_member(db_session, tenant, pending_transfer, payer_member):
    """Only the receiver can reject — payer should be denied."""
    await payment_tools.request_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(payer_member.id),
    )

    result = await payment_tools.reject_payment_review(
        db_session, str(tenant.id), str(pending_transfer.id),
        requester_member_id=str(payer_member.id),
    )
    assert result["success"] is False
    assert "access denied" in result["message"].lower()


# ── _bankqr EMV builder ──────────────────────────────────────────────────────


def test_build_bank_qr_payload_returns_emv_string():
    from courtpay_mcp.tools._bankqr import build_bank_qr_payload

    payload = build_bank_qr_payload(
        bank_bin="970422",
        bank_account_number="0123456789",
        amount=120000,
        transfer_content="BMTEST123",
    )
    assert payload.startswith("000201")
    assert "6304" in payload  # CRC tag present, followed by 4-char checksum
    assert len(payload) > 50
    assert "vietqr.io" not in payload


def test_build_bank_qr_payload_rejects_zero_amount():
    from courtpay_mcp.tools._bankqr import build_bank_qr_payload

    with pytest.raises(ValueError, match="greater than 0"):
        build_bank_qr_payload("970422", "123", 0, "BMTEST")


# ── partially_paid QR behavior ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_generate_qr_for_partially_paid_uses_remaining_amount(
    db_session, tenant, cash_out, payer_member, paid_member, pending_transfer,
):
    """Partially_paid transfers must generate a QR for the remaining amount."""
    pending_transfer.status = "partially_paid"
    pending_transfer.paid_amount = 70000  # amount = 120000, so remaining = 50000
    await db_session.flush()

    result = await payment_tools.generate_bank_transfer_qr(
        db_session, str(tenant.id), str(pending_transfer.id),
    )

    assert result["success"] is True
    data = result["data"]
    assert data["amount"] == 120000  # full original
    assert data["paid_amount"] == 70000
    assert data["remaining_amount"] == 50000
    assert data["status"] == "partially_paid"
    # VietQR EMV payload always carries the numeric amount, so the QR encodes
    # the remaining amount (50000), not the full amount.
    assert "50000" in data["qr_payload"]
    assert "120000" not in data["qr_payload"]


@pytest.mark.asyncio
async def test_generate_qr_rejects_fully_settled_partial(
    db_session, tenant, pending_transfer,
):
    """A partially_paid transfer with paid_amount == amount has no remaining debt."""
    pending_transfer.status = "partially_paid"
    pending_transfer.paid_amount = pending_transfer.amount
    await db_session.flush()

    result = await payment_tools.generate_bank_transfer_qr(
        db_session, str(tenant.id), str(pending_transfer.id),
    )
    assert result["success"] is False
    assert "remaining" in result["message"].lower()


@pytest.mark.asyncio
async def test_payment_review_admin_overrides(db_session, tenant, payer_member, paid_member):
    """Test that group admins and owners can perform payment reviews on behalf of transactors, while unrelated standard members are blocked."""
    # Alice is group owner/admin
    alice = TenantMember(
        tenant_id=tenant.id,
        name="Alice",
        phone="0999000003",
        balance=0,
        role="owner",
    )
    # Dave is unrelated standard member
    dave = TenantMember(
        tenant_id=tenant.id,
        name="Dave",
        phone="0999000004",
        balance=0,
        role="member",
    )
    db_session.add_all([alice, dave])
    await db_session.flush()

    t = Transfer(
        tenant_id=tenant.id,
        from_member_id=payer_member.id,
        to_member_id=paid_member.id,
        amount=50000,
        description="Admin test transfer",
        created_by=payer_member.id,
        status="pending",
    )
    db_session.add(t)
    await db_session.flush()

    # 1. Dave (unrelated member) tries to request review -> Access denied
    res_dave_req = await payment_tools.request_payment_review(
        db_session, str(tenant.id), str(t.id),
        requester_member_id=str(dave.id),
    )
    assert res_dave_req["success"] is False
    assert "access denied" in res_dave_req["message"].lower()

    # 2. Alice (owner/admin) requests review on behalf of transactor -> Success
    res_admin_req = await payment_tools.request_payment_review(
        db_session, str(tenant.id), str(t.id),
        requester_member_id=str(alice.id),
    )
    assert res_admin_req["success"] is True
    assert res_admin_req["data"]["status"] == "progressing"

    # 3. Dave (unrelated member) tries to reject review -> Access denied
    res_dave_rej = await payment_tools.reject_payment_review(
        db_session, str(tenant.id), str(t.id),
        requester_member_id=str(dave.id),
    )
    assert res_dave_rej["success"] is False
    assert "access denied" in res_dave_rej["message"].lower()

    # 4. Alice (owner/admin) rejects review on behalf of receiver -> Success
    res_admin_rej = await payment_tools.reject_payment_review(
        db_session, str(tenant.id), str(t.id),
        requester_member_id=str(alice.id),
    )
    assert res_admin_rej["success"] is True
    assert res_admin_rej["data"]["status"] == "rejected"

    # Move back to progressing for approval test
    t.status = "progressing"
    await db_session.flush()

    # 5. Dave tries to approve -> Access denied
    res_dave_app = await payment_tools.approve_payment_review(
        db_session, str(tenant.id), str(t.id),
        requester_member_id=str(dave.id),
    )
    assert res_dave_app["success"] is False
    assert "access denied" in res_dave_app["message"].lower()

    # 6. Alice (owner/admin) approves review on behalf of receiver -> Success
    res_admin_app = await payment_tools.approve_payment_review(
        db_session, str(tenant.id), str(t.id),
        requester_member_id=str(alice.id),
    )
    assert res_admin_app["success"] is True
    assert res_admin_app["data"]["status"] == "completed"
