"""The payment webhooks.

Matching an incoming bank webhook to the transfer or settlement it
settles, and applying it.
"""

import uuid
from sqlalchemy import select
from courtpay.models.payment import PaymentWebhook
from courtpay.services.payments.bankqr import (
    extract_settlement_content,
    extract_transfer_content,
    parse_settlement_content,
    parse_transfer_content,
)
from courtpay.shared.time import now_utc
from courtpay.models.transfer import Transfer
from courtpay.services.members.balance import recalculate
from courtpay.services.settlements import port as settlements_port


def _parse_transfer_content_id(parsed_payment) -> uuid.UUID | None:
    """Extract the transfer id encoded in a webhook's content or description."""
    content = extract_transfer_content(parsed_payment.content)
    description = extract_transfer_content(parsed_payment.description)
    for text in (content, description):
        if not text:
            continue
        transfer_id = parse_transfer_content(text)
        if transfer_id:
            return transfer_id
    return None


def _parse_settlement_content_id(parsed_payment) -> uuid.UUID | None:
    """Extract the settlement batch id encoded in a webhook's content or description."""
    content = extract_settlement_content(parsed_payment.content)
    description = extract_settlement_content(parsed_payment.description)
    for text in (content, description):
        if not text:
            continue
        batch_id = parse_settlement_content(text)
        if batch_id:
            return batch_id
    return None


class PaymentWebhooksMixin:
    """The payment webhooks."""

    async def _parse_and_verify_webhook(
        self,
        user_id: uuid.UUID,
        payload: dict,
        auth_header: str | None,
    ):
        """Validate the webhook against the user's secret and parse it."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("User not found")

        validate_payload = payload.copy()
        if auth_header:
            validate_payload["auth_header"] = auth_header

        if not self.parser.validate(validate_payload, user.webhook_secret):
            raise ValueError("Invalid authentication")

        return self.parser.parse(payload)

    async def _apply_webhook_to_settlement_batch(
        self,
        webhook: PaymentWebhook,
        settlement_batch,
        amount: int,
    ) -> PaymentWebhook:
        """Apply a webhook payment to a matched settlement batch."""
        try:
            await settlements_port.apply_payment(
                self.db,
                settlement_batch.id,
                amount=amount,
            )
            webhook.status = "matched"
            await self.db.flush()
            return webhook
        except ValueError:
            webhook.status = "unmatched"
            await self.db.flush()
            return webhook

    async def _apply_webhook_to_debt_transfer(
        self,
        webhook: PaymentWebhook,
        transfer: Transfer,
        amount: int,
    ) -> PaymentWebhook:
        """Apply a webhook payment to a member-to-member debt transfer."""
        # Debt transfer: route through the creditor's settlement batch so
        # partial/over/under payments are tracked consistently.
        batch = await settlements_port.get_or_create_batch(
            self.db,
            tenant_id=transfer.tenant_id,
            from_member_id=transfer.from_member_id,
            to_member_id=transfer.to_member_id,
            created_by=transfer.from_member_id,
        )
        await settlements_port.apply_payment(
            self.db,
            batch.id,
            amount=amount,
        )
        webhook.status = "matched"
        webhook.matched_transfer_id = transfer.id
        await self.db.flush()
        return webhook

    async def _apply_webhook_to_matched_transfer(
        self,
        webhook: PaymentWebhook,
        transfer: Transfer,
        amount: int,
    ) -> PaymentWebhook:
        """Apply a webhook payment to a matched transfer record."""
        # Top-up transfer (no sender): only exact-or-over payment makes sense.
        if transfer.from_member_id is None:
            return await self._apply_webhook_to_topup(webhook, transfer, amount)

        if transfer.status in ["pending", "progressing", "partially_paid"]:
            return await self._apply_webhook_to_debt_transfer(webhook, transfer, amount)

        webhook.status = "duplicate"
        webhook.matched_transfer_id = transfer.id
        await self.db.flush()
        return webhook

    async def _apply_webhook_to_matches(
        self,
        webhook: PaymentWebhook,
        parsed,
    ) -> PaymentWebhook:
        """Match a webhook against settlement batches then transfers."""
        # Try settlement match
        settlement_batch = await self._find_matching_settlement_batch(parsed)
        if settlement_batch is not None:
            return await self._apply_webhook_to_settlement_batch(
                webhook, settlement_batch, parsed.amount
            )

        # Try transfer match
        transfer = await self._find_matching_transfer(parsed)
        if transfer is not None:
            return await self._apply_webhook_to_matched_transfer(
                webhook, transfer, parsed.amount
            )

        # No match → unmatched
        webhook.status = "unmatched"
        await self.db.flush()
        return webhook

    async def process_webhook(
        self,
        user_id: uuid.UUID,
        provider: str,
        payload: dict,
        auth_header: str | None = None,
    ) -> PaymentWebhook:
        # 1. Validate against USER secret
        parsed = await self._parse_and_verify_webhook(user_id, payload, auth_header)

        # 2. Check duplicate (transaction_id is unique per provider)
        existing = await self._find_webhook_by_transaction_id(
            provider, parsed.transaction_id
        )
        if existing:
            return existing

        # 3. Try to resolve tenant_id from content
        tenant_id = await self._resolve_tenant_from_content(parsed)

        # 4. Create webhook record
        webhook = await self.webhook_repo.create(
            tenant_id=tenant_id,
            provider=provider,
            parser_type=type(self.parser).__name__,
            provider_transaction_id=parsed.transaction_id,
            status="received",
            parsed_payload=parsed.model_dump(mode="json"),
            raw_payload=payload,
        )

        # 5. No tenant resolved → unmatched
        if tenant_id is None:
            webhook.status = "unmatched"
            await self.db.flush()
            return webhook

        # 6-8. Match against settlement batches / transfers
        return await self._apply_webhook_to_matches(webhook, parsed)

    async def _apply_webhook_to_topup(
        self,
        webhook: PaymentWebhook,
        transfer: Transfer,
        amount: int,
    ) -> PaymentWebhook:
        """Apply a webhook payment to a top-up transfer."""
        if amount < transfer.amount:
            webhook.status = "unmatched"
            await self.db.flush()
            return webhook

        now = now_utc()
        if transfer.status != "completed":
            transfer.status = "completed"
            transfer.paid_amount = transfer.amount
            transfer.completed_at = now
            transfer.settled_by_webhook_id = webhook.id

        overpayment = amount - transfer.amount
        if overpayment > 0:
            credit = Transfer(
                tenant_id=transfer.tenant_id,
                cash_out_id=None,
                from_member_id=None,
                to_member_id=transfer.to_member_id,
                amount=overpayment,
                paid_amount=overpayment,
                description="Overpayment from webhook top-up",
                created_by=transfer.to_member_id,
                status="completed",
                settlement_method="manual",
                source="webhook",
                completed_at=now,
            )
            self.db.add(credit)

        await recalculate(self.db, transfer.to_member_id)
        webhook.status = "matched"
        webhook.matched_transfer_id = transfer.id
        await self.db.flush()
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{transfer.tenant_id}:*")
        return webhook

    async def _find_webhook_by_transaction_id(
        self,
        provider: str,
        transaction_id: str | None,
    ) -> PaymentWebhook | None:
        if not transaction_id:
            return None

        stmt = select(PaymentWebhook).where(
            PaymentWebhook.provider == provider,
            PaymentWebhook.provider_transaction_id == transaction_id,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def _find_matching_transfer(
        self,
        parsed_payment,
    ) -> Transfer | None:
        transfer_id = _parse_transfer_content_id(parsed_payment)
        if transfer_id is None:
            return None

        transfer = await self.transfer_repo.get_by_id(transfer_id)
        if not transfer:
            return None

        if transfer.status not in ["pending", "progressing"]:
            return None

        return transfer

    async def _find_matching_settlement_batch(
        self,
        parsed_payment,
    ):
        """Find a pending settlement batch matching the STL content in webhook."""
        from courtpay.models.settlement import SettlementBatch

        batch_id = _parse_settlement_content_id(parsed_payment)
        if batch_id is None:
            return None

        batch = await self.db.get(SettlementBatch, batch_id)
        if not batch:
            return None

        if batch.status != "pending":
            return None

        return batch

    async def _fetch_pending_member_transfers(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
    ) -> list[Transfer]:
        """Load the member's pending outgoing transfers, oldest first."""
        from sqlalchemy import select

        stmt = (
            select(Transfer)
            .where(
                Transfer.tenant_id == tenant_id,
                Transfer.from_member_id == member_id,
                Transfer.status.in_(["pending", "progressing", "partially_paid"]),
            )
            .order_by(Transfer.created_at.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
