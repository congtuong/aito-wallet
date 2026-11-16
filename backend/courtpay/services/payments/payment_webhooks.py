"""The payment webhooks.

Matching an incoming bank webhook to the transfer or settlement it
settles, and applying it.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from courtpay.shared.roles import is_staff
from courtpay.models.payment import PaymentWebhook
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.members.balance import recalculate
from courtpay.services.payments.bankqr import (
    extract_settlement_content,
    extract_transfer_content,
    parse_settlement_content,
    parse_transfer_content,
)
from courtpay.services.settlements import port as settlements_port
from courtpay.shared.time import now_utc


def _payload_transaction_id(payload: dict) -> str | None:
    """The provider's own transaction id, as a string (it arrives as an int)."""
    raw = payload.get("id")
    return None if raw is None else str(raw)


def _parse_transfer_content_id(parsed_payment) -> uuid.UUID | None:
    """Extract the transfer id encoded in a webhook's content or description."""
    content = extract_transfer_content(parsed_payment.content)
    description = extract_transfer_content(parsed_payment.description)
    code = extract_transfer_content(getattr(parsed_payment, "code", None))
    for text in (content, description, code):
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
    code = extract_settlement_content(getattr(parsed_payment, "code", None))
    for text in (content, description, code):
        if not text:
            continue
        batch_id = parse_settlement_content(text)
        if batch_id:
            return batch_id
    return None


class PaymentWebhooksMixin:
    """The payment webhooks."""

    async def _receiver_may_attest(
        self,
        *,
        user_id: uuid.UUID,
        tenant_id: uuid.UUID,
        creditor_member_id: uuid.UUID,
    ) -> bool:
        """Whether *user_id* may turn this delivery into a settled record.

        The provider secret proves which merchant account was configured —
        not whose ledger the money belongs to. A delivery may only be
        applied when the webhook owner is the creditor of that debt (their
        bank received the money), or an admin of the tenant that owns the
        debt. Without this gate any account could settle a debt it shares
        no relationship with, purely from a known transfer id.
        """
        rows = (
            (
                await self.db.execute(
                    select(TenantMember).where(
                        TenantMember.tenant_id == tenant_id,
                        TenantMember.user_id == user_id,
                        TenantMember.archived_at.is_(None),
                    )
                )
            )
            .scalars()
            .all()
        )
        if not rows:
            return False
        if any(member.id == creditor_member_id for member in rows):
            return True
        return any(is_staff(member.role) for member in rows)

    async def _verify_webhook(
        self,
        user_id: uuid.UUID,
        payload: dict,
        auth_header: str | None,
    ):
        """Validate the webhook against the merchant's own secret."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("User not found")

        validate_payload = payload.copy()
        if auth_header:
            validate_payload["auth_header"] = auth_header

        if not self.parser.validate(validate_payload, user.webhook_secret):
            raise ValueError("Invalid authentication")

        return user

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
                origin="webhook",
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
            notify=False,
        )
        await settlements_port.apply_payment(
            self.db,
            batch.id,
            amount=amount,
            origin="webhook",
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
        settlement_batch = await self._find_matching_settlement_batch(
            parsed, user_id=webhook.user_id
        )
        if settlement_batch is not None:
            return await self._apply_webhook_to_settlement_batch(
                webhook, settlement_batch, parsed.amount
            )

        # Try transfer match
        transfer = await self._find_matching_transfer(parsed, user_id=webhook.user_id)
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
        # 1. Validate against the merchant's own secret
        await self._verify_webhook(user_id, payload, auth_header)

        # 2. Money-out events are not ours to apply — but they still must be
        #    acknowledged, or the provider retries them forever.
        if payload.get("transferType") not in (None, "in"):
            webhook, _ = await self._insert_webhook_if_new(
                user_id=user_id,
                tenant_id=None,
                provider=provider,
                parser_type=type(self.parser).__name__,
                provider_transaction_id=_payload_transaction_id(payload),
                status="ignored",
                parsed_payload={},
                raw_payload=payload,
            )
            return webhook

        parsed = self.parser.parse(payload)

        # 3. Try to resolve tenant_id from content
        tenant_id = await self._resolve_tenant_from_content(parsed, user_id=user_id)

        # 4. Insert once. The provider retries and replays deliveries, and
        #    two of them can arrive at the same time: the unique index is the
        #    authority, not the read-then-write check below.
        webhook, created = await self._insert_webhook_if_new(
            user_id=user_id,
            tenant_id=tenant_id,
            provider=provider,
            parser_type=type(self.parser).__name__,
            provider_transaction_id=parsed.transaction_id,
            status="received",
            parsed_payload=parsed.model_dump(mode="json"),
            raw_payload=payload,
        )
        if not created:
            return webhook

        # 5. No tenant resolved → unmatched
        if tenant_id is None:
            webhook.status = "unmatched"
            await self.db.flush()
            return webhook

        # 6-8. Match against settlement batches / transfers
        return await self._apply_webhook_to_matches(webhook, parsed)

    async def _insert_webhook_if_new(self, **fields) -> tuple[PaymentWebhook, bool]:
        """Insert a delivery unless this transaction was already recorded.

        Returns ``(webhook, created)``. The pre-check keeps the common replay
        cheap; the unique index on ``(user_id, provider,
        provider_transaction_id)`` settles the concurrent case, where the
        loser of the race backs out of its savepoint and returns the winner's
        row.
        """
        user_id = fields["user_id"]
        provider = fields["provider"]
        transaction_id = fields.get("provider_transaction_id")

        existing = await self._find_webhook_by_transaction_id(
            user_id, provider, transaction_id
        )
        if existing is not None:
            return existing, False

        try:
            async with self.db.begin_nested():
                webhook = PaymentWebhook(**fields)
                self.db.add(webhook)
                await self.db.flush()
        except IntegrityError:
            existing = await self._find_webhook_by_transaction_id(
                user_id, provider, transaction_id
            )
            if existing is None:
                raise
            return existing, False
        return webhook, True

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
        user_id: uuid.UUID,
        provider: str,
        transaction_id: str | None,
    ) -> PaymentWebhook | None:
        if not transaction_id:
            return None

        stmt = select(PaymentWebhook).where(
            PaymentWebhook.user_id == user_id,
            PaymentWebhook.provider == provider,
            PaymentWebhook.provider_transaction_id == transaction_id,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def _find_matching_transfer(
        self,
        parsed_payment,
        *,
        user_id: uuid.UUID | None = None,
    ) -> Transfer | None:
        transfer_id = _parse_transfer_content_id(parsed_payment)
        if transfer_id is None:
            return None

        transfer = await self.transfer_repo.get_by_id(transfer_id)
        if not transfer:
            return None

        # ``partially_paid`` stays matchable: a second bank installment for
        # the same reference is a normal follow-up payment, not a replay.
        if transfer.status not in ["pending", "progressing", "partially_paid"]:
            return None

        if user_id is not None and not await self._receiver_may_attest(
            user_id=user_id,
            tenant_id=transfer.tenant_id,
            creditor_member_id=transfer.to_member_id,
        ):
            return None

        return transfer

    async def _find_matching_settlement_batch(
        self,
        parsed_payment,
        *,
        user_id: uuid.UUID | None = None,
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

        if user_id is not None and not await self._receiver_may_attest(
            user_id=user_id,
            tenant_id=batch.tenant_id,
            creditor_member_id=batch.to_member_id,
        ):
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
