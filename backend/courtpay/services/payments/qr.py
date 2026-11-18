"""The bank QR of a payment.

The QR the payer shares, and the tenant it belongs to.
"""

import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay.shared.roles import is_staff
from courtpay.models.bank_config import BankConfig
from courtpay.models.transfer import Transfer
from courtpay.models.user import User
from courtpay.services.payments.bankqr import (
    build_bank_qr_payload,
    transfer_content as bankqr_transfer_content,
)
from courtpay.services.payments.bank_list import bank_code_for_bin
from courtpay.shared.repository import SQLAlchemyRepository


class PaymentQrMixin:
    """The bank QR of a payment."""

    async def generate_bank_qr(
        self,
        tenant_id: uuid.UUID,
        requester_member_id: uuid.UUID,
        transfer_id: uuid.UUID,
        bank_config_id: uuid.UUID | None = None,
    ) -> tuple[Transfer, dict, str]:
        """Generate Bank QR for a pending bank transfer. Stateless - no DB record created."""
        transfer = await self.transfer_repo.get_by_id(transfer_id)
        transfer = _validate_transfer_for_qr(transfer, tenant_id)
        # For partially_paid transfers, QR must encode the remaining amount
        # so the receiver isn't asked to be paid in full again.
        qr_amount = transfer.remaining_amount
        if qr_amount <= 0:
            raise ValueError("Transfer has no remaining amount to settle")

        is_topup = await _resolve_qr_permissions(
            self.member_repo, transfer, tenant_id, requester_member_id
        )

        receiver_user = await _resolve_receiver_user(
            self.member_repo, self.user_repo, transfer, tenant_id, is_topup
        )

        bank_bin, bank_account_number, bank_account_name = await _resolve_bank_config(
            self.db, tenant_id, bank_config_id
        )

        bank_bin, bank_account_number, bank_account_name = (
            _apply_personal_bank_fallback(
                bank_bin,
                bank_account_number,
                bank_account_name,
                is_topup,
                receiver_user,
            )
        )

        if not bank_bin:
            raise ValueError(
                "No bank transfer configuration found for this transfer. "
                "The tenant must set a default bank account or the receiver must have bank info."
            )

        transfer_content = bankqr_transfer_content(transfer.id)
        qr_payload = build_bank_qr_payload(
            bank_bin,
            bank_account_number,
            qr_amount,
            transfer_content,
            bank_account_name=bank_account_name,
        )

        bank_details = {
            "bank_bin": bank_bin,
            "bank_account_number": bank_account_number,
            "bank_account_name": bank_account_name,
            # The app launcher addresses the beneficiary by bank code, while
            # the EMV QR carries the BIN. None when the BIN is not in the list.
            "bank_code": bank_code_for_bin(bank_bin),
            # The creditor's own wallet link. Personal, so it is never read
            # from a tenant default; a topup pays the tenant, not a member.
            "momo_link": (
                receiver_user.momo_link if not is_topup and receiver_user else None
            ),
        }

        return transfer, bank_details, qr_payload

    async def _resolve_tenant_from_content(
        self, parsed_payment, *, user_id: uuid.UUID | None = None
    ) -> uuid.UUID | None:
        """Try to determine tenant_id from transfer/settlement content.

        When *user_id* is supplied (a real provider delivery), only debts
        that user may attest to resolve at all; anything else stays
        unmatched instead of being filed under a tenant it has no claim to.
        """
        batch = await self._find_matching_settlement_batch(
            parsed_payment, user_id=user_id
        )
        if batch:
            return batch.tenant_id
        transfer = await self._find_matching_transfer(parsed_payment, user_id=user_id)
        if transfer:
            return transfer.tenant_id
        return None


def _validate_transfer_for_qr(
    transfer: Transfer | None, tenant_id: uuid.UUID
) -> Transfer:
    """Ensure the transfer exists in the tenant and is in a payable state."""
    if not transfer or transfer.tenant_id != tenant_id:
        raise LookupError("Transfer not found")
    if transfer.status not in ["pending", "progressing", "partially_paid"]:
        raise ValueError(
            "Only pending, progressing, and partially_paid transfers can generate a bank QR"
        )
    return transfer


def _authorize_qr_topup(
    transfer: Transfer,
    requester_member_id: uuid.UUID,
    is_admin: bool,
) -> None:
    """Authorize a bank QR request for a topup transfer."""
    # Topup: to_member_id is the one paying to the tenant
    is_payer = transfer.to_member_id == requester_member_id
    if not is_payer and not is_admin:
        raise ValueError(
            "Only the member being topped up or an admin can generate a bank QR"
        )


def _authorize_qr_member_transfer(
    transfer: Transfer,
    requester_member_id: uuid.UUID,
    is_admin: bool,
) -> None:
    """Authorize a bank QR request for a member-to-member transfer."""
    is_payer = transfer.from_member_id == requester_member_id
    is_receiver = transfer.to_member_id == requester_member_id
    if not is_payer and not is_receiver and not is_admin:
        raise ValueError("Only the payer, receiver, or an admin can generate a bank QR")


def _authorize_qr_for_transfer(
    transfer: Transfer,
    requester_member_id: uuid.UUID,
    is_admin: bool,
) -> None:
    """Check the requester against the transfer's direction."""
    if transfer.from_member_id is None:
        _authorize_qr_topup(transfer, requester_member_id, is_admin)
    else:
        _authorize_qr_member_transfer(transfer, requester_member_id, is_admin)


async def _resolve_qr_permissions(
    member_repo: SQLAlchemyRepository,
    transfer: Transfer,
    tenant_id: uuid.UUID,
    requester_member_id: uuid.UUID,
) -> bool:
    """Authorize the requester; report whether the transfer is a topup.

    Determine who should be the payer and receiver from a bank perspective
    If it's a topup (from_member_id is None):
      Real-world Payer: The member (to_member_id)
      Real-world Receiver: The Tenant
    If it's a transfer between members:
      Real-world Payer: from_member_id
      Real-world Receiver: to_member_id
    """
    requester = await member_repo.get_by_id(requester_member_id)
    if not requester or requester.tenant_id != tenant_id:
        raise LookupError("Requester member not found")

    is_admin = is_staff(requester.role)
    is_topup = transfer.from_member_id is None

    _authorize_qr_for_transfer(transfer, requester_member_id, is_admin)
    return is_topup


async def _resolve_receiver_user(
    member_repo: SQLAlchemyRepository,
    user_repo: SQLAlchemyRepository,
    transfer: Transfer,
    tenant_id: uuid.UUID,
    is_topup: bool,
) -> User | None:
    """Resolve the receiver's user (holder of personal bank details)."""
    if is_topup:
        return None
    receiver_member = await member_repo.get_by_id(transfer.to_member_id)
    if not receiver_member or receiver_member.tenant_id != tenant_id:
        raise LookupError("Receiver member not found")
    if receiver_member.user_id:
        return await user_repo.get_by_id(receiver_member.user_id)
    return None


async def _resolve_bank_config(
    db: AsyncSession, tenant_id: uuid.UUID, bank_config_id: uuid.UUID | None
) -> tuple[str | None, str | None, str | None]:
    """Determine bank account info from bank_config_id or the tenant default."""
    if bank_config_id:
        # Use specific bank config
        stmt = select(BankConfig).where(
            BankConfig.id == bank_config_id,
            BankConfig.tenant_id == tenant_id,
        )
        result = await db.execute(stmt)
        config = result.scalar_one_or_none()
        if not config:
            raise ValueError("Bank config not found")
        return config.bank_bin, config.bank_account_number, config.bank_account_name

    # Try tenant default config
    stmt = select(BankConfig).where(
        BankConfig.tenant_id == tenant_id,
        BankConfig.is_default.is_(True),
    )
    result = await db.execute(stmt)
    default_config = result.scalar_one_or_none()
    if default_config:
        return (
            default_config.bank_bin,
            default_config.bank_account_number,
            default_config.bank_account_name,
        )
    return None, None, None


def _apply_personal_bank_fallback(
    bank_bin: str | None,
    bank_account_number: str | None,
    bank_account_name: str | None,
    is_topup: bool,
    receiver_user: User | None,
) -> tuple[str | None, str | None, str | None]:
    """Fall back to the user's personal bank fields if it's NOT a topup."""
    if not bank_bin and not is_topup and receiver_user:
        if all(
            [
                receiver_user.bank_bin,
                receiver_user.bank_account_number,
                receiver_user.bank_account_name,
            ]
        ):
            return (
                receiver_user.bank_bin,
                receiver_user.bank_account_number,
                receiver_user.bank_account_name,
            )
    return bank_bin, bank_account_number, bank_account_name
