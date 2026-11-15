"""The bank details behind a settlement.

Which account the money goes to — the batch's, the tenant's
default or the creditor's — and the QR built from it.
"""

from sqlalchemy import select
from courtpay.models.settlement import SettlementBatch
from courtpay.models.tenant_member import TenantMember


class SettlementBankMixin:
    """The bank details behind a settlement."""

    async def _bank_details_from_batch_config(
        self, batch: SettlementBatch
    ) -> tuple[str | None, str | None, str | None]:
        """Bank details from the batch's explicit bank_config_id."""
        from courtpay.models.bank_config import BankConfig

        if not batch.bank_config_id:
            return None, None, None
        config = await self.session.get(BankConfig, batch.bank_config_id)
        # The batch stores a configuration id; it is only meaningful when
        # that account belongs to the batch's tenant. A stale or foreign
        # id must never route the QR to someone else's account.
        if not config or config.tenant_id != batch.tenant_id:
            return None, None, None
        return config.bank_bin, config.bank_account_number, config.bank_account_name

    async def _bank_details_from_tenant_default(
        self, batch: SettlementBatch
    ) -> tuple[str | None, str | None, str | None]:
        """Bank details from the tenant's default bank config."""
        from courtpay.models.bank_config import BankConfig

        stmt = select(BankConfig).where(
            BankConfig.tenant_id == batch.tenant_id,
            BankConfig.is_default.is_(True),
        )
        config = (await self.session.execute(stmt)).scalar_one_or_none()
        if not config:
            return None, None, None
        return config.bank_bin, config.bank_account_number, config.bank_account_name

    async def _bank_details_from_creditor_user(
        self, batch: SettlementBatch
    ) -> tuple[str | None, str | None, str | None]:
        """Bank details from the creditor member's linked user profile."""
        from courtpay.models.user import User

        member = await self.session.get(TenantMember, batch.to_member_id)
        if not member or not member.user_id:
            return None, None, None
        user = await self.session.get(User, member.user_id)
        if not user or not all(
            [user.bank_bin, user.bank_account_number, user.bank_account_name]
        ):
            return None, None, None
        return user.bank_bin, user.bank_account_number, user.bank_account_name

    async def _bank_details_from_any_tenant_config(
        self, batch: SettlementBatch
    ) -> tuple[str | None, str | None, str | None]:
        """Bank details from any bank config owned by the tenant."""
        from courtpay.models.bank_config import BankConfig

        stmt = (
            select(BankConfig).where(BankConfig.tenant_id == batch.tenant_id).limit(1)
        )
        config = (await self.session.execute(stmt)).scalar_one_or_none()
        if not config:
            return None, None, None
        return config.bank_bin, config.bank_account_number, config.bank_account_name

    async def _resolve_bank_details(
        self, batch: SettlementBatch
    ) -> tuple[str | None, str | None, str | None]:
        """Walk the fallback chain until a bank bin is found.

        Fallback chain: explicit bank_config_id → tenant default → creditor's
        user bank fields → any tenant config.
        """
        resolvers = (
            self._bank_details_from_batch_config,
            self._bank_details_from_tenant_default,
            self._bank_details_from_creditor_user,
            self._bank_details_from_any_tenant_config,
        )
        for resolver in resolvers:
            bank_bin, bank_account_number, bank_account_name = await resolver(batch)
            if bank_bin:
                return bank_bin, bank_account_number, bank_account_name
        return None, None, None

    async def generate_qr(
        self, batch: SettlementBatch
    ) -> tuple[str | None, dict | None]:
        """Generate a VietQR EMV payload + bank details for a settlement batch.

        Fallback chain: explicit bank_config_id → tenant default → creditor's
        user bank fields → any tenant config.
        """
        (
            bank_bin,
            bank_account_number,
            bank_account_name,
        ) = await self._resolve_bank_details(batch)

        if not bank_bin:
            return None, None

        remaining_amount = self._remaining_transfer_amount(batch)
        if remaining_amount <= 0:
            return None, None

        # Late import — build_bank_qr_payload pulls in cryptography optionally.
        from courtpay.services.payments.bankqr import (
            build_bank_qr_payload,
            settlement_content,
        )

        content = settlement_content(batch.id)
        qr_payload = build_bank_qr_payload(
            bank_bin,
            bank_account_number,
            remaining_amount,
            content,
            bank_account_name=bank_account_name,
        )
        bank_details = {
            "bank_bin": bank_bin,
            "bank_account_number": bank_account_number,
            "bank_account_name": bank_account_name,
        }
        return qr_payload, bank_details
