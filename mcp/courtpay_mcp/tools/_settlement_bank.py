"""The bank details behind a settlement.

Which account the money goes to — the tenant's default, the member's own,
or one given explicitly — and the QR built from it.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay_mcp.models.settlement import SettlementBatch
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.models.bank_config import BankConfig
from courtpay_mcp.tools._bankqr import build_bank_qr_payload, get_bank_name
from courtpay_mcp.tools._response import fail


async def _validate_bank_config_id(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
    bank_config_id: str | None,
) -> dict | None:
    """Reject a bank config that is malformed or belongs to another tenant."""
    if not bank_config_id:
        return None
    try:
        config_uuid = uuid.UUID(str(bank_config_id))
    except (TypeError, ValueError):
        return fail("Invalid bank_config_id.")
    config = await db.get(BankConfig, config_uuid)
    if not config or config.tenant_id != tenant_uuid:
        return fail("Bank config not found in this group.")
    return None

async def _resolve_bank_details(
    db: AsyncSession,
    batch: SettlementBatch,
) -> dict | None:
    """Resolve bank details for settlement QR.

    Priority: batch bank_config_id → tenant default bank_config → creditor's user bank info.
    """
    # 1. Explicit bank config
    details = await _resolve_explicit_bank_details(db, batch)
    if details:
        return details

    # 2. Tenant default bank config
    details = await _resolve_default_bank_details(db, batch)
    if details:
        return details

    # 3. Creditor's user bank info
    return await _resolve_member_bank_details(db, batch)

def _bank_details_payload(
    bank_bin: str | None,
    bank_account_number: str | None,
    bank_account_name: str | None,
) -> dict:
    """Build the bank details payload used by settlement QR codes."""
    return {
        "bank_bin": bank_bin,
        "bank_account_number": bank_account_number,
        "bank_account_name": bank_account_name,
    }

async def _resolve_explicit_bank_details(
    db: AsyncSession,
    batch: SettlementBatch,
) -> dict | None:
    """Resolve the bank details of the batch's explicit bank config."""
    if not batch.bank_config_id:
        return None
    config = await db.get(BankConfig, batch.bank_config_id)
    if not config or config.tenant_id != batch.tenant_id:
        return None
    return _bank_details_payload(
        config.bank_bin,
        config.bank_account_number,
        config.bank_account_name,
    )

async def _resolve_default_bank_details(
    db: AsyncSession,
    batch: SettlementBatch,
) -> dict | None:
    """Resolve the bank details of the tenant's default bank config."""
    stmt = select(BankConfig).where(
        BankConfig.tenant_id == batch.tenant_id,
        BankConfig.is_default.is_(True),
    )
    result = await db.execute(stmt)
    default_config = result.scalar_one_or_none()
    if not default_config:
        return None
    return _bank_details_payload(
        default_config.bank_bin,
        default_config.bank_account_number,
        default_config.bank_account_name,
    )

async def _resolve_member_bank_details(
    db: AsyncSession,
    batch: SettlementBatch,
) -> dict | None:
    """Resolve the bank details stored on the creditor's user profile."""
    to_member = await db.get(TenantMember, batch.to_member_id)
    if not to_member or not to_member.user_id:
        return None
    from courtpay_mcp.models.user import User
    user = await db.get(User, to_member.user_id)
    if not user:
        return None
    # The API only stores complete bank configs, so all three or none.
    if not all([user.bank_bin, user.bank_account_number, user.bank_account_name]):
        return None
    return _bank_details_payload(
        user.bank_bin,
        user.bank_account_number,
        user.bank_account_name,
    )

def _build_settlement_qr(batch: SettlementBatch, bank_details: dict) -> tuple[str, str]:
    """Build the STL-prefixed transfer content and VietQR payload for a batch."""
    transfer_content = f"STL{batch.id.hex}"
    qr_payload = build_bank_qr_payload(
        bank_bin=bank_details["bank_bin"],
        bank_account_number=bank_details["bank_account_number"],
        amount=batch.total_amount,
        transfer_content=transfer_content,
        bank_account_name=bank_details["bank_account_name"],
    )
    return transfer_content, qr_payload

def _build_net_settlement_qr(
    batch: SettlementBatch,
    bank_details: dict | None,
) -> tuple[str, str | None]:
    """Build the transfer content and VietQR payload for a net settlement batch."""
    transfer_content = f"STL{batch.id.hex}"
    if not bank_details:
        return transfer_content, None
    qr_payload = build_bank_qr_payload(
        bank_bin=bank_details["bank_bin"],
        bank_account_number=bank_details["bank_account_number"],
        amount=batch.total_amount,
        transfer_content=transfer_content,
        bank_account_name=bank_details["bank_account_name"],
    )
    return transfer_content, qr_payload

def _net_settlement_bank_fields(
    bank_details: dict | None,
) -> tuple[str | None, str | None, str | None, str | None]:
    """Return the bank fields of a net settlement item, or Nones when absent."""
    if not bank_details:
        return None, None, None, None
    return (
        get_bank_name(bank_details["bank_bin"]),
        bank_details["bank_bin"],
        bank_details["bank_account_number"],
        bank_details["bank_account_name"],
    )
