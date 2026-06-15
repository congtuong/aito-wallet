"""Payment service for manual payments and webhook ingestion."""

import uuid

from datetime import UTC, datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bank_config import BankConfig
from app.models.payment import PaymentWebhook
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.models.user import User
from app.services.members.balance import recalculate
from app.services.payments.bankqr import (
    build_bank_qr_payload,
    extract_transfer_content,
    extract_settlement_content,
    parse_transfer_content,
    parse_settlement_content,
)
from app.services.payments.protocols import PaymentParser
from app.services.notifications.in_app import InAppChannel
from app.services.notifications.service import NotificationService
from app.services.settlements.service import SettlementService
from app.services.transfers.service import TransferService
from app.shared.repository import SQLAlchemyRepository
from app.shared.activity import log_activity
from app.services.cache.service import CacheService


class PaymentService:
    """Service for manual payment workflows and payment webhooks."""

    def __init__(
        self,
        db: AsyncSession,
        parser: PaymentParser,
        cache: CacheService | None = None,
    ) -> None:
        self.db = db
        self.parser = parser
        self.webhook_repo = SQLAlchemyRepository(PaymentWebhook, db)
        self.member_repo = SQLAlchemyRepository(TenantMember, db)
        self.user_repo = SQLAlchemyRepository(User, db)
        self.transfer_repo = SQLAlchemyRepository(Transfer, db)
        self.cache = cache

    async def process_webhook(
        self,
        user_id: uuid.UUID,
        provider: str,
        payload: dict,
        auth_header: str | None = None,
    ) -> PaymentWebhook:
        # 1. Validate against USER secret
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("User not found")

        validate_payload = payload.copy()
        if auth_header:
            validate_payload["auth_header"] = auth_header

        if not self.parser.validate(validate_payload, user.webhook_secret):
            raise ValueError("Invalid authentication")

        parsed = self.parser.parse(payload)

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

        # 6. Try settlement match
        settlement_batch = await self._find_matching_settlement_batch(parsed)
        if settlement_batch is not None:
            try:
                await SettlementService(self.db).apply_payment(
                    batch_id=settlement_batch.id,
                    amount=parsed.amount,
                )
                webhook.status = "matched"
                await self.db.flush()
                return webhook
            except ValueError:
                webhook.status = "unmatched"
                await self.db.flush()
                return webhook

        # 7. Try transfer match
        transfer = await self._find_matching_transfer(parsed)
        if transfer is not None:
            if transfer.amount != parsed.amount:
                webhook.status = "unmatched"
                await self.db.flush()
                return webhook

            if transfer.status in ["pending", "progressing"]:
                completed_transfer = await TransferService(
                    self.db, cache=self.cache
                ).complete(
                    transfer.id,
                    settled_by_webhook_id=webhook.id,
                )
                webhook.status = "matched"
                webhook.matched_transfer_id = completed_transfer.id
                await self.db.flush()
                return webhook

            webhook.status = "duplicate"
            webhook.matched_transfer_id = transfer.id
            await self.db.flush()
            return webhook

        # 8. No match → unmatched
        webhook.status = "unmatched"
        await self.db.flush()
        return webhook

    async def record_manual(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        amount: int,
        description: str | None = None,
    ) -> Transfer:
        """
        Record a manual cash payment from a member.

        Applies the cash to the member's oldest pending transfers (payer = member)
        sorted by created_at. The cash amount must exactly cover one or more whole
        pending transfers; otherwise the payment is rejected and no balances are
        changed. This prevents accidental top-up transfers that corrupt balances.
        """
        stmt = (
            select(Transfer)
            .where(
                Transfer.tenant_id == tenant_id,
                Transfer.from_member_id == member_id,
                Transfer.status.in_(["pending", "progressing"]),
            )
            .order_by(Transfer.created_at.asc())
        )
        result = await self.db.execute(stmt)
        pending_transfers = list(result.scalars().all())

        if not pending_transfers:
            raise ValueError("No pending transfers to settle for this member.")

        # Select oldest transfers that fit within the cash amount.
        selected: list[Transfer] = []
        selected_total = 0
        for transfer in pending_transfers:
            if selected_total == amount:
                break
            if transfer.amount <= amount - selected_total:
                selected.append(transfer)
                selected_total += transfer.amount

        if not selected:
            raise ValueError(
                "Cash amount does not cover any pending transfer. "
                "Record a payment that matches or exceeds the smallest debt."
            )

        if selected_total != amount:
            raise ValueError(
                "Cash amount does not fully settle the covered pending transfers. "
                "Record a payment that exactly covers whole debts."
            )

        transfer_service = TransferService(self.db, cache=self.cache)
        completed_transfers: list[Transfer] = []
        for transfer in selected:
            completed = await transfer_service.complete(
                transfer.id,
                settled_by_webhook_id=None,
            )
            completed_transfers.append(completed)

        await log_activity(
            self.db,
            tenant_id,
            member_id,
            "completed",
            "payment",
            completed_transfers[0].id,
            {"amount": amount, "description": description},
        )
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
        return completed_transfers[0]

    async def verify(
        self,
        tenant_id: uuid.UUID,
        payment_id: uuid.UUID,
        verifier_member_id: uuid.UUID,
    ) -> Transfer:
        transfer = await self.transfer_repo.get_by_id(payment_id)
        if not transfer or transfer.tenant_id != tenant_id:
            raise ValueError("Payment not found")
        if transfer.status != "pending":
            raise ValueError(f"Cannot verify payment with status: {transfer.status}")
        if transfer.from_member_id is not None:
            raise ValueError("Not a topup transfer")

        transfer.status = "completed"
        transfer.verified_by = verifier_member_id
        transfer.completed_at = datetime.now(UTC)
        await self.db.flush()

        await log_activity(
            self.db,
            tenant_id,
            verifier_member_id,
            "verified",
            "payment",
            transfer.id,
        )
        await recalculate(self.db, transfer.to_member_id)
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
        return transfer

    async def reject(
        self,
        tenant_id: uuid.UUID,
        payment_id: uuid.UUID,
        verifier_member_id: uuid.UUID,
    ) -> Transfer:
        transfer = await self.transfer_repo.get_by_id(payment_id)
        if not transfer or transfer.tenant_id != tenant_id:
            raise ValueError(f"Payment {payment_id} not found")
        if transfer.status not in ["pending", "progressing"]:
            raise ValueError(f"Cannot reject payment with status: {transfer.status}")

        verifier = await self.member_repo.get_by_id(verifier_member_id)
        if not verifier or verifier.tenant_id != transfer.tenant_id:
            raise ValueError("Verifier not found or not in tenant")

        is_receiver = transfer.to_member_id == verifier_member_id
        is_admin = verifier.role in ["admin", "owner"]

        if not is_receiver and not is_admin:
            raise ValueError(
                "Only the receiver or an admin can reject the payment review"
            )

        transfer.status = "rejected"
        transfer.verified_by = verifier_member_id
        await self.db.flush()

        await log_activity(
            self.db,
            transfer.tenant_id,
            verifier_member_id,
            "rejected",
            "payment",
            transfer.id,
        )
        if self.cache:
            await self.cache.clear_pattern(f"tenant:{tenant_id}:*")
        return transfer

    async def request_review(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
        requester_id: uuid.UUID,
    ) -> Transfer:
        transfer = await self.transfer_repo.get_by_id(transfer_id)
        if not transfer or transfer.tenant_id != tenant_id:
            raise ValueError(f"Payment {transfer_id} not found")
        if transfer.status != "pending":
            raise ValueError(
                f"Cannot request review for transfer with status: {transfer.status}"
            )

        requester = await self.member_repo.get_by_id(requester_id)
        if not requester or requester.tenant_id != transfer.tenant_id:
            raise ValueError("Requester not found or not in tenant")

        is_admin = requester.role in ["admin", "owner"]
        is_topup = transfer.from_member_id is None
        payer_id = transfer.to_member_id if is_topup else transfer.from_member_id
        if payer_id != requester_id and not is_admin:
            raise ValueError("Only the payer or an admin can request a payment review")

        transfer.status = "progressing"
        await self.db.flush()

        # Create notification for the receiver

        channel = InAppChannel(self.db)
        notif_service = NotificationService(channel)

        # Get sender name
        sender = await self.member_repo.get_by_id(requester_id)
        sender_name = sender.name if sender else "Ai đó"

        from app.services.notifications.actions import (
            NotificationAction,
            NotificationMetadata,
        )

        actions = NotificationMetadata(
            actions=[
                NotificationAction(
                    id="approve",
                    label="Chấp nhận",
                    url=f"/api/tenants/{transfer.tenant_id}/payments/{transfer.id}/approve",
                    method="POST",
                    variant="primary",
                ),
                NotificationAction(
                    id="reject",
                    label="Từ chối",
                    url=f"/api/tenants/{transfer.tenant_id}/payments/{transfer.id}/reject",
                    method="POST",
                    variant="destructive",
                ),
            ]
        )

        await notif_service.create(
            tenant_id=transfer.tenant_id,
            member_id=transfer.to_member_id,
            type="transfer_approval",
            title="Yêu cầu xác nhận thanh toán",
            message=f"{sender_name} đã gửi yêu cầu xác nhận thanh toán {transfer.amount:,} VND",
            notif_metadata=actions.to_dict(),
        )

        if self.cache:
            await self.cache.clear_pattern(f"tenant:{transfer.tenant_id}:*")
        return transfer

    async def approve_payment(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
        approver_id: uuid.UUID,
    ) -> Transfer:
        transfer = await self.transfer_repo.get_by_id(transfer_id)
        if not transfer or transfer.tenant_id != tenant_id:
            raise ValueError(f"Payment {transfer_id} not found")
        if transfer.status != "progressing":
            raise ValueError(f"Cannot approve transfer with status: {transfer.status}")
        approver = await self.member_repo.get_by_id(approver_id)
        if not approver or approver.tenant_id != transfer.tenant_id:
            raise ValueError("Approver not found or not in tenant")

        is_receiver = transfer.to_member_id == approver_id
        is_admin = approver.role in ["admin", "owner"]

        if not is_receiver and not is_admin:
            raise ValueError(
                "Only the receiver or an admin can approve the payment review"
            )

        transfer.status = "completed"
        transfer.verified_by = approver_id
        transfer.completed_at = datetime.now(UTC)
        await self.db.flush()

        await log_activity(
            self.db,
            transfer.tenant_id,
            approver_id,
            "approved",
            "payment",
            transfer.id,
        )

        await recalculate(self.db, transfer.to_member_id)
        if transfer.from_member_id:
            await recalculate(self.db, transfer.from_member_id)

        if self.cache:
            await self.cache.clear_pattern(f"tenant:{transfer.tenant_id}:*")
        return transfer

    async def reject_payment(
        self,
        tenant_id: uuid.UUID,
        transfer_id: uuid.UUID,
        rejecter_id: uuid.UUID,
    ) -> Transfer:
        return await self.reject(tenant_id, transfer_id, rejecter_id)

    async def list_payments(
        self,
        tenant_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        source: str | None = None,
        status: str | None = None,
        member_id: uuid.UUID | None = None,
    ) -> tuple[list[Transfer], int]:
        stmt = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.is_(None),
        )
        if source:
            stmt = stmt.where(Transfer.source == source)
        if status:
            stmt = stmt.where(Transfer.status == status)
        if member_id:
            stmt = stmt.where(Transfer.to_member_id == member_id)

        stmt = stmt.order_by(Transfer.created_at.desc())

        return await self.transfer_repo.get_paginated(
            stmt=stmt, page=page, page_size=page_size
        )

    async def generate_bank_qr(
        self,
        tenant_id: uuid.UUID,
        requester_member_id: uuid.UUID,
        transfer_id: uuid.UUID,
        bank_config_id: uuid.UUID | None = None,
    ) -> tuple[Transfer, dict, str]:
        """Generate Bank QR for a pending bank transfer. Stateless - no DB record created."""
        transfer = await self.transfer_repo.get_by_id(transfer_id)
        if not transfer or transfer.tenant_id != tenant_id:
            raise LookupError("Transfer not found")
        if transfer.status not in ["pending", "progressing"]:
            raise ValueError(
                "Only pending and progressing transfers can generate a bank QR"
            )

        # Determine who should be the payer and receiver from a bank perspective
        # If it's a topup (from_member_id is None):
        #   Real-world Payer: The member (to_member_id)
        #   Real-world Receiver: The Tenant
        # If it's a transfer between members:
        #   Real-world Payer: from_member_id
        #   Real-world Receiver: to_member_id

        requester = await self.member_repo.get_by_id(requester_member_id)
        if not requester or requester.tenant_id != tenant_id:
            raise LookupError("Requester member not found")

        is_admin = requester.role in ["admin", "owner"]
        is_topup = transfer.from_member_id is None

        if is_topup:
            # Topup: to_member_id is the one paying to the tenant
            is_payer = transfer.to_member_id == requester_member_id
            if not is_payer and not is_admin:
                raise ValueError(
                    "Only the member being topped up or an admin can generate a bank QR"
                )
        else:
            # Member-to-Member: from_member_id pays to to_member_id
            is_payer = transfer.from_member_id == requester_member_id
            is_receiver = transfer.to_member_id == requester_member_id
            if not is_payer and not is_receiver and not is_admin:
                raise ValueError(
                    "Only the payer, receiver, or an admin can generate a bank QR"
                )

        receiver_user = None
        if not is_topup:
            receiver_member = await self.member_repo.get_by_id(transfer.to_member_id)
            if not receiver_member or receiver_member.tenant_id != tenant_id:
                raise LookupError("Receiver member not found")
            if receiver_member.user_id:
                receiver_user = await self.user_repo.get_by_id(receiver_member.user_id)

        # Determine bank account info from bank_config_id, tenant default, or user personal bank
        bank_bin = None
        bank_account_number = None
        bank_account_name = None

        if bank_config_id:
            # Use specific bank config
            stmt = select(BankConfig).where(
                BankConfig.id == bank_config_id,
                BankConfig.tenant_id == tenant_id,
            )
            result = await self.db.execute(stmt)
            config = result.scalar_one_or_none()
            if not config:
                raise ValueError("Bank config not found")
            bank_bin = config.bank_bin
            bank_account_number = config.bank_account_number
            bank_account_name = config.bank_account_name
        else:
            # Try tenant default config
            stmt = select(BankConfig).where(
                BankConfig.tenant_id == tenant_id,
                BankConfig.is_default.is_(True),
            )
            result = await self.db.execute(stmt)
            default_config = result.scalar_one_or_none()
            if default_config:
                bank_bin = default_config.bank_bin
                bank_account_number = default_config.bank_account_number
                bank_account_name = default_config.bank_account_name

        # Fall back to user's personal bank fields if it's NOT a topup
        if not bank_bin and not is_topup and receiver_user:
            if all(
                [
                    receiver_user.bank_bin,
                    receiver_user.bank_account_number,
                    receiver_user.bank_account_name,
                ]
            ):
                bank_bin = receiver_user.bank_bin
                bank_account_number = receiver_user.bank_account_number
                bank_account_name = receiver_user.bank_account_name

        if not bank_bin:
            raise ValueError(
                "No bank transfer configuration found for this transfer. "
                "The tenant must set a default bank account or the receiver must have bank info."
            )

        transfer_content = f"BM{transfer.id.hex.upper()}"
        qr_payload = build_bank_qr_payload(
            bank_bin,
            bank_account_number,
            transfer.amount,
            transfer_content,
            bank_account_name=bank_account_name,
        )

        bank_details = {
            "bank_bin": bank_bin,
            "bank_account_number": bank_account_number,
            "bank_account_name": bank_account_name,
        }

        return transfer, bank_details, qr_payload

    async def _resolve_tenant_from_content(self, parsed_payment) -> uuid.UUID | None:
        """Try to determine tenant_id from transfer/settlement content."""
        batch = await self._find_matching_settlement_batch(parsed_payment)
        if batch:
            return batch.tenant_id
        transfer = await self._find_matching_transfer(parsed_payment)
        if transfer:
            return transfer.tenant_id
        return None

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
        transfer_content = extract_transfer_content(parsed_payment.content)
        if not transfer_content:
            transfer_content = extract_transfer_content(parsed_payment.description)
        if not transfer_content:
            return None

        transfer_id = parse_transfer_content(transfer_content)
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
        from app.models.settlement import SettlementBatch

        content = extract_settlement_content(parsed_payment.content)
        if not content:
            content = extract_settlement_content(parsed_payment.description)
        if not content:
            return None

        batch_id = parse_settlement_content(content)
        if batch_id is None:
            return None

        batch = await self.db.get(SettlementBatch, batch_id)
        if not batch:
            return None

        if batch.status != "pending":
            return None

        return batch
