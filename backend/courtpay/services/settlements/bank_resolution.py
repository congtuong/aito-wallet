"""Where a settlement's money goes.

One fallback chain serves every surface that shows a settlement QR: the
settlement batch page and the close notification that asks a debtor to pay.
Keeping it in one place prevents the two from disagreeing about whether a
tenant is "configured" — a creditor with personal bank fields is configured
even when the tenant never set a default account.

Chain: explicit ``bank_config_id`` → tenant default → creditor's User bank
fields → any tenant config (deterministic order, so a multi-account tenant
does not route to a different account on every request).
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.bank_config import BankConfig
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User

BankDetails = tuple[str | None, str | None, str | None]


def _details(config: BankConfig) -> BankDetails:
    return config.bank_bin, config.bank_account_number, config.bank_account_name


async def _from_explicit_config(
    session: AsyncSession, tenant_id: uuid.UUID, bank_config_id: uuid.UUID | None
) -> BankDetails:
    if not bank_config_id:
        return None, None, None
    config = await session.get(BankConfig, bank_config_id)
    # A stale or foreign id must never route the QR to someone else's account.
    if not config or config.tenant_id != tenant_id:
        return None, None, None
    return _details(config)


async def _from_tenant_default(
    session: AsyncSession, tenant_id: uuid.UUID
) -> BankDetails:
    stmt = (
        select(BankConfig)
        .where(
            BankConfig.tenant_id == tenant_id,
            BankConfig.is_default.is_(True),
        )
        .order_by(BankConfig.created_at.asc(), BankConfig.id.asc())
        .limit(1)
    )
    config = (await session.execute(stmt)).scalar_one_or_none()
    if not config:
        return None, None, None
    return _details(config)


async def _from_creditor_user(
    session: AsyncSession, tenant_id: uuid.UUID, creditor_member_id: uuid.UUID
) -> BankDetails:
    member = await session.get(TenantMember, creditor_member_id)
    if not member or member.tenant_id != tenant_id or not member.user_id:
        return None, None, None
    user = await session.get(User, member.user_id)
    # The API only stores a complete config (`AuthService.update_bank_account`
    # rejects partial values), so all three fields are present or none are.
    if not user or not all(
        [user.bank_bin, user.bank_account_number, user.bank_account_name]
    ):
        return None, None, None
    return user.bank_bin, user.bank_account_number, user.bank_account_name


async def _from_any_tenant_config(
    session: AsyncSession, tenant_id: uuid.UUID
) -> BankDetails:
    stmt = (
        select(BankConfig)
        .where(BankConfig.tenant_id == tenant_id)
        .order_by(BankConfig.created_at.asc(), BankConfig.id.asc())
        .limit(1)
    )
    config = (await session.execute(stmt)).scalar_one_or_none()
    if not config:
        return None, None, None
    return _details(config)


async def resolve_creditor_momo_link(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    creditor_member_id: uuid.UUID,
) -> str | None:
    """The creditor's own MoMo receive link, or ``None``.

    Personal by design: only a linked member (one with a ``users`` row) can
    publish it, and it is never borrowed from a tenant-level configuration.
    """
    member = await session.get(TenantMember, creditor_member_id)
    if not member or member.tenant_id != tenant_id or not member.user_id:
        return None
    user = await session.get(User, member.user_id)
    return user.momo_link if user else None


async def resolve_settlement_bank_details(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    creditor_member_id: uuid.UUID,
    bank_config_id: uuid.UUID | None = None,
) -> BankDetails:
    """Walk the settlement fallback chain until a bank bin is found."""
    details = await _from_explicit_config(session, tenant_id, bank_config_id)
    if details[0]:
        return details
    details = await _from_tenant_default(session, tenant_id)
    if details[0]:
        return details
    details = await _from_creditor_user(session, tenant_id, creditor_member_id)
    if details[0]:
        return details
    details = await _from_any_tenant_config(session, tenant_id)
    if details[0]:
        return details
    return None, None, None
