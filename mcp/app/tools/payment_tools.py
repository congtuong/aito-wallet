"""MCP tools for payment workflows using direct DB access.

No backend HTTP proxy — all operations use repositories and the shared database.
All mutation tools require requester_member_id for actor verification.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cash_out import CashOut
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.models.user import User
from app.services.balance import recalculate
from app.tools._bankqr import build_bank_qr_payload, get_bank_name
from app.tools._response import ok, fail


async def generate_bank_transfer_qr(
    db: AsyncSession,
    tenant_id: str,
    transfer_id: str,
) -> dict:
    """Generate a VietQR URL for a pending or partially_paid transfer.

    For partially_paid transfers, the QR encodes the REMAINING amount (not
    the full amount) so the payer is not asked to be paid in full again.
    """
    tenant_uuid = uuid.UUID(tenant_id)
    transfer_uuid = uuid.UUID(transfer_id)

    # Fetch transfer
    stmt = select(Transfer).where(
        Transfer.id == transfer_uuid,
        Transfer.tenant_id == tenant_uuid,
    )
    result = await db.execute(stmt)
    transfer = result.scalar_one_or_none()

    if not transfer:
        return fail(f"Transfer {transfer_id} not found")

    # Accept partially_paid so the user can finish paying a partial debt.
    if transfer.status not in ("pending", "progressing", "partially_paid"):
        return fail(
            f"Transfer is '{transfer.status}', expected 'pending', 'progressing', or 'partially_paid'"
        )

    if not transfer.from_member_id:
        return fail("Transfer has no payer (from_member_id is null)")

    # Resolve bank account via: Transfer → cash_out → paid_by member → user bank info
    if not transfer.cash_out_id:
        return fail("Transfer has no associated expense (cash_out_id is null)")

    cash_out = await db.get(CashOut, transfer.cash_out_id)
    if not cash_out:
        return fail("Associated expense not found")

    paid_member = await db.get(TenantMember, cash_out.paid_by)
    if not paid_member or not paid_member.user_id:
        return fail("Paid member has no linked user account")

    paid_user = await db.get(User, paid_member.user_id)
    if not paid_user or not all([
        paid_user.bank_bin,
        paid_user.bank_account_number,
        paid_user.bank_account_name,
    ]):
        return fail(
            f"Member '{paid_member.name}' has not configured their bank account. "
            "Ask them to set up bank info first."
        )

    bank_bin = paid_user.bank_bin
    bank_account_number = paid_user.bank_account_number
    bank_account_name = paid_user.bank_account_name

    # For partially_paid transfers, the QR must encode the remaining amount,
    # not the full amount, so the payer isn't overcharged.
    qr_amount = transfer.amount - transfer.paid_amount
    if qr_amount <= 0:
        return fail("Transfer has no remaining amount to settle")

    # Build transfer content (BM prefix + transfer ID hex)
    transfer_content = f"BM{transfer_uuid.hex}"

    # Build QR payload
    qr_payload = build_bank_qr_payload(
        bank_bin=bank_bin,
        bank_account_number=bank_account_number,
        amount=qr_amount,
        transfer_content=transfer_content,
        bank_account_name=bank_account_name,
    )

    return ok(
        "Bank transfer QR generated",
        {
            "transfer_id": str(transfer.id),
            "amount": transfer.amount,
            "paid_amount": transfer.paid_amount,
            "remaining_amount": qr_amount,
            "description": transfer.description,
            "transfer_content": transfer_content,
            "status": transfer.status,
            "bank_name": get_bank_name(bank_bin),
            "bank_bin": bank_bin,
            "bank_account_number": bank_account_number,
            "bank_account_name": bank_account_name,
            "qr_payload": qr_payload,
        },
    )


async def request_payment_review(
    db: AsyncSession,
    tenant_id: str,
    payment_id: str,
    requester_member_id: str,
) -> dict:
    """Payer confirms money sent. Status: pending → progressing.

    Only the payer (from_member) can request a payment review.
    """
    tenant_uuid = uuid.UUID(tenant_id)
    payment_uuid = uuid.UUID(payment_id)
    requester_uuid = uuid.UUID(requester_member_id)

    stmt = select(Transfer).where(
        Transfer.id == payment_uuid,
        Transfer.tenant_id == tenant_uuid,
    )
    result = await db.execute(stmt)
    transfer = result.scalar_one_or_none()

    if not transfer:
        return fail(f"Transfer {payment_id} not found")

    if transfer.status != "pending":
        return fail(f"Transfer is '{transfer.status}', expected 'pending'")

    # Authorization: only the payer (from_member) or an admin/owner can request review
    if transfer.from_member_id != requester_uuid:
        from app.repositories.member_repo import MemberRepo
        member_repo = MemberRepo(db)
        requester_member = await member_repo.get_by_id(requester_uuid)
        if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
            return fail("Access denied: only the payer or admins/owners can request payment review.")

    transfer.status = "progressing"
    await db.flush()

    return ok(
        "Payment review requested",
        {
            "id": str(transfer.id),
            "status": transfer.status,
            "amount": transfer.amount,
        },
    )


async def approve_payment_review(
    db: AsyncSession,
    tenant_id: str,
    payment_id: str,
    requester_member_id: str,
) -> dict:
    """Receiver confirms money received. Status: progressing → completed.

    Only the receiver (to_member) can approve payment.
    """
    tenant_uuid = uuid.UUID(tenant_id)
    payment_uuid = uuid.UUID(payment_id)
    requester_uuid = uuid.UUID(requester_member_id)

    stmt = select(Transfer).where(
        Transfer.id == payment_uuid,
        Transfer.tenant_id == tenant_uuid,
    )
    result = await db.execute(stmt)
    transfer = result.scalar_one_or_none()

    if not transfer:
        return fail(f"Transfer {payment_id} not found")

    if transfer.status != "progressing":
        return fail(f"Transfer is '{transfer.status}', expected 'progressing'")

    # Authorization: only the receiver (to_member) or an admin/owner can approve
    if transfer.to_member_id != requester_uuid:
        from app.repositories.member_repo import MemberRepo
        member_repo = MemberRepo(db)
        requester_member = await member_repo.get_by_id(requester_uuid)
        if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
            return fail("Access denied: only the receiver or admins/owners can approve this payment.")

    transfer.status = "completed"
    transfer.paid_amount = transfer.amount
    transfer.completed_at = datetime.now(timezone.utc)
    await db.flush()

    # Recalculate balances for both members
    if transfer.from_member_id:
        await recalculate(db, transfer.from_member_id)
    await recalculate(db, transfer.to_member_id)

    return ok(
        "Payment approved",
        {
            "id": str(transfer.id),
            "status": transfer.status,
            "amount": transfer.amount,
        },
    )


async def reject_payment_review(
    db: AsyncSession,
    tenant_id: str,
    payment_id: str,
    requester_member_id: str,
) -> dict:
    """Receiver rejects payment. Status: progressing → rejected.

    Only the receiver (to_member) can reject payment.
    """
    tenant_uuid = uuid.UUID(tenant_id)
    payment_uuid = uuid.UUID(payment_id)
    requester_uuid = uuid.UUID(requester_member_id)

    stmt = select(Transfer).where(
        Transfer.id == payment_uuid,
        Transfer.tenant_id == tenant_uuid,
    )
    result = await db.execute(stmt)
    transfer = result.scalar_one_or_none()

    if not transfer:
        return fail(f"Transfer {payment_id} not found")

    if transfer.status != "progressing":
        return fail(f"Transfer is '{transfer.status}', expected 'progressing'")

    # Authorization: only the receiver (to_member) or an admin/owner can reject
    if transfer.to_member_id != requester_uuid:
        from app.repositories.member_repo import MemberRepo
        member_repo = MemberRepo(db)
        requester_member = await member_repo.get_by_id(requester_uuid)
        if not requester_member or requester_member.tenant_id != tenant_uuid or requester_member.role not in ("admin", "owner"):
            return fail("Access denied: only the receiver or admins/owners can reject this payment.")

    transfer.status = "rejected"
    await db.flush()

    return ok(
        "Payment rejected",
        {
            "id": str(transfer.id),
            "status": transfer.status,
            "amount": transfer.amount,
        },
    )
