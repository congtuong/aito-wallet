"""The bank details behind a settlement.

Which account the money goes to — the batch's, the tenant's
default or the creditor's — and the QR built from it.
"""

from courtpay.models.settlement import SettlementBatch
from courtpay.services.payments.bank_list import (
    bank_code_for_bin,
    bank_short_name_for_bin,
)
from courtpay.services.settlements.bank_resolution import (
    resolve_creditor_momo_link,
    resolve_settlement_bank_details,
)


class SettlementBankMixin:
    """The bank details behind a settlement."""

    async def _resolve_bank_details(
        self, batch: SettlementBatch
    ) -> tuple[str | None, str | None, str | None]:
        """Walk the shared settlement fallback chain."""
        return await resolve_settlement_bank_details(
            self.session,
            tenant_id=batch.tenant_id,
            creditor_member_id=batch.to_member_id,
            bank_config_id=batch.bank_config_id,
        )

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
            "bank_code": bank_code_for_bin(bank_bin),
            "bank_name": bank_short_name_for_bin(bank_bin),
            "momo_link": await resolve_creditor_momo_link(
                self.session,
                tenant_id=batch.tenant_id,
                creditor_member_id=batch.to_member_id,
            ),
        }
        return qr_payload, bank_details
