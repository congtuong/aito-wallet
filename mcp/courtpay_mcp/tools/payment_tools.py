"""MCP tools for payment workflows using direct DB access.

No backend HTTP proxy — all operations use repositories and the shared database.
All mutation tools require requester_member_id for actor verification.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.models.cash_out import CashOut
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.models.user import User
from courtpay_mcp.services.balance import recalculate
from courtpay_mcp.tools._authorization import is_tenant_admin, require_active_member
from courtpay_mcp.tools._bankqr import build_bank_qr_payload, get_bank_name
from courtpay_mcp.tools._response import ok, fail


async def _fetch_transfer(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    transfer_uuid: uuid.UUID,
) -> Transfer | None:
    """Load a transfer scoped to its tenant, or None when it does not exist."""
    stmt = select(Transfer).where(
        Transfer.id == transfer_uuid,
        Transfer.tenant_id == tenant_uuid,
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


def _validate_qr_transfer_state(transfer: Transfer) -> str | None:
    """Return an error message when the transfer cannot be turned into a QR."""
    # Accept partially_paid so the user can finish paying a partial debt.
    if transfer.status not in ("pending", "progressing", "partially_paid"):
        return (
            f"Transfer is '{transfer.status}', expected 'pending', 'progressing', or 'partially_paid'"
        )

    if not transfer.from_member_id:
        return "Transfer has no payer (from_member_id is null)"

    return None


async def _load_paying_member(
    db: AsyncSession,
    transfer: Transfer,
) -> tuple[TenantMember | None, str | None]:
    """Resolve the member who paid the expense behind a transfer.

    Returns (member, error_message); exactly one of them is set.
    """
    # Resolve bank account via: Transfer → cash_out → paid_by member → user bank info
    if not transfer.cash_out_id:
        return None, "Transfer has no associated expense (cash_out_id is null)"

    cash_out = await db.get(CashOut, transfer.cash_out_id)
    if not cash_out:
        return None, "Associated expense not found"

    paid_member = await db.get(TenantMember, cash_out.paid_by)
    if not paid_member or not paid_member.user_id:
        return None, "Paid member has no linked user account"

    return paid_member, None


async def _load_paying_user(
    db: AsyncSession,
    paid_member: TenantMember,
) -> tuple[User | None, str | None]:
    """Load the user account holding the payer's bank details.

    Returns (user, error_message); exactly one of them is set.
    """
    paid_user = await db.get(User, paid_member.user_id)
    if not paid_user or not all([
        paid_user.bank_bin,
        paid_user.bank_account_number,
        paid_user.bank_account_name,
    ]):
        return None, (
            f"Member '{paid_member.name}' has not configured their bank account. "
            "Ask them to set up bank info first."
        )

    return paid_user, None


async def _resolve_qr_bank_account(
    db: AsyncSession,
    transfer: Transfer,
) -> tuple[User | None, str | None]:
    """Resolve the bank account that a transfer QR should point at.

    Returns (user, error_message); exactly one of them is set.
    """
    error = _validate_qr_transfer_state(transfer)
    if error:
        return None, error

    paid_member, error = await _load_paying_member(db, transfer)
    if error:
        return None, error

    return await _load_paying_user(db, paid_member)


async def _check_review_authorization(
    db: AsyncSession,
    requester_uuid: uuid.UUID,
    tenant_uuid: uuid.UUID,
    party_member_id: uuid.UUID | None,
    deny_message: str,
) -> str | None:
    """Return an error message when the requester may not drive a review."""
    from courtpay_mcp.repositories.member_repo import MemberRepo
    try:
        requester_member = await require_active_member(
            MemberRepo(db), tenant_uuid, str(requester_uuid), deny_message
        )
    except ValueError:
        return deny_message
    if party_member_id == requester_uuid:
        return None
    if is_tenant_admin(requester_member, tenant_uuid):
        return None
    return deny_message


async def _recalculate_transfer_balances(db: AsyncSession, transfer: Transfer) -> None:
    """Recalculate balances for both members involved in a transfer."""
    if transfer.from_member_id:
        await recalculate(db, transfer.from_member_id)
    await recalculate(db, transfer.to_member_id)


def _build_qr_payload(
    bank_user: User,
    qr_amount: int,
    transfer_uuid: uuid.UUID,
) -> tuple[str, str]:
    """Build the transfer content and the EMV QR payload for a transfer."""
    # Build transfer content (BM prefix + transfer ID hex)
    transfer_content = f"BM{transfer_uuid.hex}"

    # Build QR payload
    qr_payload = build_bank_qr_payload(
        bank_bin=bank_user.bank_bin,
        bank_account_number=bank_user.bank_account_number,
        amount=qr_amount,
        transfer_content=transfer_content,
        bank_account_name=bank_user.bank_account_name,
    )
    return transfer_content, qr_payload


async def _member_name(db: AsyncSession, member_id) -> str | None:
    """The display name of a member id, or None when it does not resolve."""
    if not member_id:
        return None
    member = await db.get(TenantMember, member_id)
    return member.name if member else None


def _qr_response_data(
    transfer: Transfer,
    bank_user: User,
    qr_amount: int,
    transfer_content: str,
    qr_payload: str,
    from_member_name: str | None = None,
    to_member_name: str | None = None,
) -> dict:
    """Assemble the machine-readable payload returned for a generated QR.

    The member names ride along so the UI can caption the image with
    "Transfer X to Y" instead of only the raw account number.
    """
    return {
        "transfer_id": str(transfer.id),
        "amount": transfer.amount,
        "paid_amount": transfer.paid_amount,
        "remaining_amount": qr_amount,
        "description": transfer.description,
        "transfer_content": transfer_content,
        "status": transfer.status,
        "from_member_name": from_member_name,
        "to_member_name": to_member_name,
        "bank_name": get_bank_name(bank_user.bank_bin),
        "bank_bin": bank_user.bank_bin,
        "bank_account_number": bank_user.bank_account_number,
        "bank_account_name": bank_user.bank_account_name,
        "qr_payload": qr_payload,
    }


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

    transfer = await _fetch_transfer(db, tenant_uuid, transfer_uuid)
    if not transfer:
        return fail(f"Transfer {transfer_id} not found")

    bank_user, error = await _resolve_qr_bank_account(db, transfer)
    if error:
        return fail(error)

    # For partially_paid transfers, the QR must encode the remaining amount,
    # not the full amount, so the payer isn't overcharged.
    qr_amount = transfer.amount - transfer.paid_amount
    if qr_amount <= 0:
        return fail("Transfer has no remaining amount to settle")

    transfer_content, qr_payload = _build_qr_payload(bank_user, qr_amount, transfer_uuid)
    from_member_name = await _member_name(db, transfer.from_member_id)
    to_member_name = await _member_name(db, transfer.to_member_id)

    return ok(
        "Bank transfer QR generated",
        _qr_response_data(
            transfer,
            bank_user,
            qr_amount,
            transfer_content,
            qr_payload,
            from_member_name=from_member_name,
            to_member_name=to_member_name,
        ),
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

    transfer = await _fetch_transfer(db, tenant_uuid, payment_uuid)
    if not transfer:
        return fail(f"Transfer {payment_id} not found")

    if transfer.status != "pending":
        return fail(f"Transfer is '{transfer.status}', expected 'pending'")

    # Authorization: only the payer (from_member) or an admin/owner can request review
    error = await _check_review_authorization(
        db,
        requester_uuid,
        tenant_uuid,
        transfer.from_member_id,
        "Access denied: only the payer or admins/owners can request payment review.",
    )
    if error:
        return fail(error)

    transfer.status = "progressing"
    await db.flush()
    from courtpay_mcp.services.notifications import (
        notify_payment_review_requested,
        revoke_for_target,
        transfer_review_sender_name,
    )

    try:
        await revoke_for_target(db, "transfer", transfer.id)
        sender_name = await transfer_review_sender_name(db, transfer)
        await notify_payment_review_requested(db, transfer, sender_name)
    except ValueError as exc:
        await db.rollback()
        return fail(str(exc))
    await db.commit()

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

    transfer = await _fetch_transfer(db, tenant_uuid, payment_uuid)
    if not transfer:
        return fail(f"Transfer {payment_id} not found")

    if transfer.status != "progressing":
        return fail(f"Transfer is '{transfer.status}', expected 'progressing'")

    # Authorization: only the receiver (to_member) or an admin/owner can approve
    error = await _check_review_authorization(
        db,
        requester_uuid,
        tenant_uuid,
        transfer.to_member_id,
        "Access denied: only the receiver or admins/owners can approve this payment.",
    )
    if error:
        return fail(error)

    transfer.status = "completed"
    transfer.paid_amount = transfer.amount
    transfer.completed_at = datetime.now(timezone.utc)
    await db.flush()

    # Recalculate balances for both members
    await _recalculate_transfer_balances(db, transfer)

    from courtpay_mcp.services.notifications import (
        cancel_settlements_for_transfers,
        reconcile_pair_settlement,
        settle_for_member,
    )

    await cancel_settlements_for_transfers(db, [transfer])
    await settle_for_member(db, requester_uuid, "transfer", transfer.id)
    await reconcile_pair_settlement(
        db, tenant_uuid, transfer.from_member_id, transfer.to_member_id
    )
    await db.commit()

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

    transfer = await _fetch_transfer(db, tenant_uuid, payment_uuid)
    if not transfer:
        return fail(f"Transfer {payment_id} not found")

    if transfer.status != "progressing":
        return fail(f"Transfer is '{transfer.status}', expected 'progressing'")

    # Authorization: only the receiver (to_member) or an admin/owner can reject
    error = await _check_review_authorization(
        db,
        requester_uuid,
        tenant_uuid,
        transfer.to_member_id,
        "Access denied: only the receiver or admins/owners can reject this payment.",
    )
    if error:
        return fail(error)

    transfer.status = "rejected"
    await db.flush()
    from courtpay_mcp.services.notifications import (
        cancel_settlements_for_transfers,
        reconcile_pair_settlement,
        settle_for_member,
    )

    await cancel_settlements_for_transfers(db, [transfer])
    await settle_for_member(db, requester_uuid, "transfer", transfer.id)
    await reconcile_pair_settlement(
        db, tenant_uuid, transfer.from_member_id, transfer.to_member_id
    )
    await db.commit()

    return ok(
        "Payment rejected",
        {
            "id": str(transfer.id),
            "status": transfer.status,
            "amount": transfer.amount,
        },
    )
