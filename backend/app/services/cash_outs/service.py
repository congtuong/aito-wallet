from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from app.models.tenant_member import TenantMember
from app.services.cash_outs.custom_split import CustomSplit
from app.services.cash_outs.equal_split import EqualSplit
from app.services.cash_outs.percentage_split import PercentageSplit
from app.services.cash_outs.protocols import SplitStrategy
from app.services.members.balance import recalculate
from app.services.notifications.factory import build_worker_channels
from app.services.transfers.service import TransferService
from app.shared.repository import SQLAlchemyRepository
from app.shared.activity import log_activity
from app.tasks.queue import TaskQueue

if TYPE_CHECKING:
    from app.models.transfer import Transfer


logger = logging.getLogger(__name__)


class CashOutService:
    """Service for managing cash outs."""

    _split_strategies: dict[str, SplitStrategy] = {
        "equal": EqualSplit(),
        "custom": CustomSplit(),
        "percentage": PercentageSplit(),
    }

    def __init__(
        self,
        session: AsyncSession,
        queue: TaskQueue | None = None,
    ):
        self.session = session
        self.queue = queue
        self.repo = SQLAlchemyRepository(CashOut, session)

    async def create(
        self,
        tenant_id: uuid.UUID,
        created_by: uuid.UUID,
        paid_by: uuid.UUID,
        title: str | None,
        category: str,
        line_items_data: list[dict],
        notes: str | None = None,
        discount_amount: int = 0,
    ) -> CashOut:
        """Create a new cash out with line items and per-line equal splits."""
        if not line_items_data:
            raise ValueError("At least one line item is required")

        processed_items = self._prepare_line_items(line_items_data)
        discount_amount = self._normalize_cash_out_discount(
            discount_amount, processed_items
        )
        all_member_ids = {paid_by}
        for item in processed_items:
            all_member_ids.update(item["participant_ids"])

        await self._validate_tenant_members(tenant_id, all_member_ids)
        total_amount = self._calculate_cash_out_total(processed_items, discount_amount)
        effective_title = title or processed_items[0]["description"]
        line_shares_list = self._apply_line_item_discounts_to_line_shares(
            processed_items,
            [self._calculate_line_shares(item) for item in processed_items],
        )
        line_shares_list = self._apply_cash_out_discount_to_line_shares(
            line_shares_list,
            discount_amount,
        )

        cash_out = CashOut(
            tenant_id=tenant_id,
            created_by=created_by,
            paid_by=paid_by,
            title=effective_title,
            category=category,
            total_amount=total_amount,
            discount_amount=discount_amount,
            status="open",
            notes=notes,
        )
        self.session.add(cash_out)
        await self.session.flush()

        for item, line_shares in zip(processed_items, line_shares_list, strict=False):
            line_item = CashOutLineItem(
                cash_out_id=cash_out.id,
                description=item["description"],
                quantity=item["quantity"],
                unit_price=item["unit_price"],
                discount_amount=item["discount_amount"],
                amount=item["amount"],
                sort_order=item["sort_order"],
            )
            self.session.add(line_item)
            await self.session.flush()

            for participant_id in item["participant_ids"]:
                self.session.add(
                    CashOutLineSplit(
                        cash_out_line_item_id=line_item.id,
                        member_id=participant_id,
                        share_amount=line_shares[str(participant_id)],
                    )
                )

        await self.session.flush()

        cash_out = await self._get_with_details(cash_out.id)
        await self._sync_settlement_transfers(cash_out)

        for member_id in self._get_affected_member_ids(cash_out):
            await recalculate(self.session, member_id)

        await log_activity(
            self.session,
            tenant_id,
            created_by,
            "created",
            "cash_out",
            cash_out.id,
            {"title": effective_title, "amount": total_amount},
        )

        # Enqueue background notification dispatch (worker fires in-app + deferred channels)
        if self.queue is not None:
            await self.queue.enqueue(
                "send_bill_notification_job",
                str(cash_out.tenant_id),
                str(cash_out.id),
                "created",
            )

        return cash_out

    async def close(self, cash_out_id: uuid.UUID) -> CashOut:
        """Close a cash out and create pending settlement transfers."""
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")
        if cash_out.status != "open":
            raise ValueError(f"Cannot close cash out with status: {cash_out.status}")

        cash_out.status = "closed"
        cash_out.closed_at = datetime.now(timezone.utc)
        await self.session.flush()

        await self._sync_settlement_transfers(cash_out)

        for member_id in self._get_affected_member_ids(cash_out):
            await recalculate(self.session, member_id)

        await log_activity(
            self.session,
            cash_out.tenant_id,
            cash_out.paid_by,
            "closed",
            "cash_out",
            cash_out.id,
        )

        # Enqueue background notification dispatch (worker fires in-app + deferred channels)
        if self.queue is not None:
            await self.queue.enqueue(
                "send_bill_notification_job",
                str(cash_out.tenant_id),
                str(cash_out.id),
                "closed",
            )

        return cash_out

    async def dispatch_bill_notifications(
        self,
        tenant_id: uuid.UUID,
        cash_out_id: uuid.UUID,
        event: str,
    ) -> None:
        """Worker-side dispatch for bill notifications.

        Called by the ARQ worker job send_bill_notification_job. Uses
        build_worker_channels — the worker IS the async background boundary,
        so in-app + telegram + email all fire inline (no re-enqueue loop).

        event: "created" or "closed".

        For "closed", each non-paid_by participant gets their share amount,
        a VietQR payload matching the existing `BM{transfer.id.hex.upper()}`
        sepay-webhook pattern, and the tenant's default bank details.
        """
        from app.models.transfer import Transfer
        from app.services.notifications.service import NotificationService

        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out or str(cash_out.tenant_id) != str(tenant_id):
            logger.warning(
                "Cash out %s not found or tenant mismatch, skipping notify",
                cash_out_id,
            )
            return

        notif = NotificationService(build_worker_channels(self.session))

        if event == "created":
            await notif.create(
                tenant_id=cash_out.tenant_id,
                member_id=cash_out.paid_by,
                type="cash_out_created",
                title=f"Hóa đơn mới: {cash_out.title}",
                message=(
                    f"Bạn đã tạo hóa đơn '{cash_out.title}' "
                    f"với tổng {cash_out.total_amount:,} VND."
                ),
                notif_metadata={"cash_out_id": str(cash_out.id)},
            )
        elif event == "closed":
            from sqlalchemy import select

            # Index pending transfers by debtor so we can attach a sepay-matching QR.
            transfer_stmt = select(Transfer).where(
                Transfer.cash_out_id == cash_out.id,
                Transfer.to_member_id == cash_out.paid_by,
                Transfer.from_member_id.isnot(None),
            )
            transfers_by_debtor = {
                t.from_member_id: t
                for t in (await self.session.execute(transfer_stmt)).scalars().all()
            }

            for share_row in self.get_member_shares(cash_out):
                member_id = share_row["member_id"]
                if member_id == cash_out.paid_by:
                    continue
                share = share_row["share_amount"]
                transfer = transfers_by_debtor.get(member_id)
                qr_payload, bank_details = await self._build_share_qr(
                    tenant_id=cash_out.tenant_id,
                    transfer=transfer,
                    amount=share,
                )
                notif_metadata: dict = {
                    "cash_out_id": str(cash_out.id),
                    "share_amount": share,
                }
                if qr_payload is not None:
                    notif_metadata["qr_payload"] = qr_payload
                if bank_details is not None:
                    notif_metadata["bank_details"] = bank_details
                await notif.create(
                    tenant_id=cash_out.tenant_id,
                    member_id=member_id,
                    type="cash_out_closed",
                    title=f"Hóa đơn đã đóng: {cash_out.title}",
                    message=(
                        f"Hóa đơn '{cash_out.title}' đã đóng. "
                        f"Bạn cần thanh toán {share:,} VND."
                    ),
                    notif_metadata=notif_metadata,
                )

    async def _build_share_qr(
        self,
        tenant_id: uuid.UUID,
        transfer: "Transfer | None",
        amount: int,
    ) -> tuple[str | None, dict | None]:
        """Build a VietQR payload for one debtor's share.

        Uses the tenant's default BankConfig. Returns (None, None) if no
        config exists. The QR `content` field follows the existing sepay
        webhook pattern: `BM{transfer.id.hex.upper()}` so a matching bank
        transfer gets matched back to this Transfer by the webhook handler.
        """
        if transfer is None:
            return None, None
        from sqlalchemy import select as _select

        from app.models.bank_config import BankConfig
        from app.services.payments.bankqr import build_bank_qr_payload

        stmt = (
            _select(BankConfig)
            .where(BankConfig.tenant_id == tenant_id, BankConfig.is_default.is_(True))
            .limit(1)
        )
        config = (await self.session.execute(stmt)).scalar_one_or_none()
        if not config:
            return None, None

        content = f"BM{transfer.id.hex.upper()}"
        qr_payload = build_bank_qr_payload(
            config.bank_bin,
            config.bank_account_number,
            amount,
            content,
            bank_account_name=config.bank_account_name,
        )
        bank_details = {
            "bank_bin": config.bank_bin,
            "bank_account_number": config.bank_account_number,
            "bank_account_name": config.bank_account_name,
        }
        return qr_payload, bank_details

    async def cancel(self, cash_out_id: uuid.UUID) -> CashOut:
        """Cancel a closed cash out and recalculate affected member balances."""
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")
        if cash_out.status != "closed":
            raise ValueError(
                f"Can only cancel closed cash outs, got: {cash_out.status}"
            )

        transfers = await TransferService(self.session).list_for_cash_out(cash_out.id)
        if any(
            transfer.status in ("completed", "partially_paid") for transfer in transfers
        ):
            raise ValueError(
                "Cannot cancel cash out with completed or partially paid settlements"
            )

        cash_out.status = "cancelled"
        for transfer in transfers:
            if transfer.status in ("pending", "progressing"):
                transfer.status = "cancelled"
        await self.session.flush()

        for member_id in self._get_affected_member_ids(cash_out):
            await recalculate(self.session, member_id)

        await log_activity(
            self.session,
            cash_out.tenant_id,
            cash_out.paid_by,
            "cancelled",
            "cash_out",
            cash_out.id,
        )
        return cash_out

    async def update(self, cash_out_id: uuid.UUID, **kwargs) -> CashOut:
        """Update a cash out (only if open)."""
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")
        if cash_out.status not in {"open", "closed"}:
            raise ValueError("Cannot edit cash out that is not open or closed")

        existing_transfers = await TransferService(self.session).list_for_cash_out(
            cash_out.id
        )
        completed_transfers = [
            transfer
            for transfer in existing_transfers
            if transfer.status == "completed"
        ]
        if (
            completed_transfers
            and "paid_by" in kwargs
            and kwargs["paid_by"] is not None
            and kwargs["paid_by"] != cash_out.paid_by
        ):
            raise ValueError("Cannot change payer after any settlement has completed")
        if completed_transfers and (
            "line_items_data" in kwargs
            or ("discount_amount" in kwargs and kwargs["discount_amount"] is not None)
        ):
            raise ValueError(
                "Cannot change line items or discount after any settlement has completed"
            )

        # Update basic fields
        for key in ["title", "notes", "category", "paid_by"]:
            if key in kwargs and kwargs[key] is not None:
                setattr(cash_out, key, kwargs[key])

        # If line items or paid_by changed, we need to validate and potentially rebuild
        if "line_items_data" in kwargs:
            processed_items = self._prepare_line_items(kwargs["line_items_data"])
            discount_amount = self._normalize_cash_out_discount(
                kwargs.get("discount_amount", cash_out.discount_amount), processed_items
            )

            # Validate all participants (including paid_by)
            all_participant_ids = {cash_out.paid_by}
            for item in processed_items:
                all_participant_ids.update(item["participant_ids"])
            await self._validate_tenant_members(cash_out.tenant_id, all_participant_ids)

            line_shares_list = self._apply_line_item_discounts_to_line_shares(
                processed_items,
                [self._calculate_line_shares(item) for item in processed_items],
            )
            line_shares_list = self._apply_cash_out_discount_to_line_shares(
                line_shares_list,
                discount_amount,
            )

            # Rebuild line items and splits
            # SQLAlchemy delete-orphan will handle deleting existing line_items and their splits
            cash_out.line_items = []
            await self.session.flush()

            for item, line_shares in zip(
                processed_items, line_shares_list, strict=False
            ):
                line_item = CashOutLineItem(
                    description=item["description"],
                    quantity=item["quantity"],
                    unit_price=item["unit_price"],
                    discount_amount=item["discount_amount"],
                    amount=item["amount"],
                    sort_order=item["sort_order"],
                )
                cash_out.line_items.append(line_item)

                for participant_id in item["participant_ids"]:
                    split = CashOutLineSplit(
                        member_id=participant_id,
                        share_amount=line_shares[str(participant_id)],
                    )
                    line_item.splits.append(split)

            cash_out.discount_amount = discount_amount
            cash_out.total_amount = self._calculate_cash_out_total(
                processed_items, discount_amount
            )

        elif "discount_amount" in kwargs and kwargs["discount_amount"] is not None:
            processed_items = self._line_items_from_cash_out(cash_out)
            discount_amount = self._normalize_cash_out_discount(
                kwargs["discount_amount"], processed_items
            )
            line_shares_list = self._apply_cash_out_discount_to_line_shares(
                [self._line_split_map(line_item) for line_item in cash_out.line_items],
                discount_amount - cash_out.discount_amount,
            )
            for line_item, line_shares in zip(
                cash_out.line_items, line_shares_list, strict=False
            ):
                for split in line_item.splits:
                    split.share_amount = line_shares[str(split.member_id)]
            cash_out.discount_amount = discount_amount
            cash_out.total_amount = self._calculate_cash_out_total(
                processed_items, discount_amount
            )

        elif "paid_by" in kwargs:
            # If only paid_by changed, still need to validate it
            await self._validate_tenant_members(cash_out.tenant_id, {cash_out.paid_by})

        await self.session.flush()

        # Re-sync transfers whenever line items or paid_by changes
        cash_out = await self._get_with_details(cash_out.id)
        await self._sync_settlement_transfers(cash_out)
        for member_id in self._get_affected_member_ids(cash_out):
            await recalculate(self.session, member_id)

        return await self._get_with_details(cash_out.id)

    async def delete(self, cash_out_id: uuid.UUID) -> bool:
        """Delete a cash out (only if open)."""
        cash_out = await self.get(cash_out_id)
        if not cash_out:
            return False
        if cash_out.status != "open":
            raise ValueError("Cannot delete cash out that is not open")

        # Capture affected members BEFORE cascade wipes line splits,
        # so we can recompute balances after deletion.
        affected_member_ids = self._get_affected_member_ids(cash_out)

        # Remove any transfers (pending/partial) tied to this cash-out.
        # Once the cash-out is gone their source is meaningless, and leaving
        # them behind leaves stale debt on member balances.
        from app.models.transfer import Transfer

        transfer_stmt = select(Transfer).where(Transfer.cash_out_id == cash_out_id)
        transfers = (await self.session.execute(transfer_stmt)).scalars().all()
        for transfer in transfers:
            await self.session.delete(transfer)
        await self.session.flush()

        await self.session.delete(cash_out)
        await self.session.flush()

        for member_id in affected_member_ids:
            await recalculate(self.session, member_id)

        await log_activity(
            self.session,
            cash_out.tenant_id,
            cash_out.created_by,  # Fallback
            "deleted",
            "cash_out",
            cash_out_id,
        )
        return True

    async def get(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out by ID."""
        stmt = select(CashOut).where(CashOut.id == cash_out_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_participants(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out with line items and line-level splits."""
        return await self._get_with_details(cash_out_id)

    def get_member_shares(self, cash_out: CashOut) -> list[dict[str, uuid.UUID | int]]:
        """Return derived cash-out member shares."""
        shares: dict[uuid.UUID, int] = {}
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                shares[split.member_id] = (
                    shares.get(split.member_id, 0) + split.share_amount
                )

        return [
            {
                "cash_out_id": cash_out.id,
                "member_id": member_id,
                "share_amount": amount,
            }
            for member_id, amount in sorted(
                shares.items(), key=lambda item: str(item[0])
            )
        ]

    async def _get_with_details(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out with nested line items and split rows."""
        stmt = (
            select(CashOut)
            .where(CashOut.id == cash_out_id)
            .options(
                selectinload(CashOut.line_items).selectinload(CashOutLineItem.splits)
            )
        )
        result = await self.session.execute(stmt)
        cash_out = result.scalar_one_or_none()
        # Force eager loading of splits to avoid SQLAlchemy lazy loading issues in async context
        if cash_out:
            for line_item in cash_out.line_items:
                _ = list(line_item.splits)
        return cash_out

    async def list(
        self,
        tenant_id: uuid.UUID,
        status: str | None = None,
        category: str | None = None,
        paid_by: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[CashOut], int]:
        """List cash outs with optional filters."""
        stmt = (
            select(CashOut)
            .where(CashOut.tenant_id == tenant_id)
            .options(
                selectinload(CashOut.line_items).selectinload(CashOutLineItem.splits)
            )
        )

        if status:
            stmt = stmt.where(CashOut.status == status)
        if category:
            stmt = stmt.where(CashOut.category == category)
        if paid_by:
            stmt = stmt.where(CashOut.paid_by == paid_by)

        stmt = stmt.order_by(CashOut.created_at.desc())
        return await self.repo.get_paginated(stmt=stmt, page=page, page_size=page_size)

    def _prepare_line_items(self, line_items_data: list[dict]) -> list[dict]:
        """Normalize line item payloads and compute derived amounts."""
        processed_items: list[dict] = []
        for index, item in enumerate(line_items_data):
            participant_ids = [
                uuid.UUID(str(participant_id))
                for participant_id in item["participant_ids"]
            ]
            if not participant_ids:
                raise ValueError("Each line item must have at least one participant")
            if len(set(participant_ids)) != len(participant_ids):
                raise ValueError(
                    "Duplicate participants are not allowed within a line item"
                )

            quantity = int(item["quantity"])
            unit_price = int(item["unit_price"])
            discount_amount = int(item.get("discount_amount", 0) or 0)
            if quantity <= 0:
                raise ValueError("Line item quantity must be greater than 0")
            if unit_price <= 0:
                raise ValueError("Line item unit_price must be greater than 0")
            if discount_amount < 0:
                raise ValueError("Line item discount_amount cannot be negative")

            subtotal_amount = quantity * unit_price
            if discount_amount > subtotal_amount:
                raise ValueError(
                    "Line item discount_amount cannot exceed line subtotal"
                )

            processed_items.append(
                {
                    "description": item["description"],
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "subtotal_amount": subtotal_amount,
                    "discount_amount": discount_amount,
                    "amount": subtotal_amount - discount_amount,
                    "split_type": self._normalize_split_type(item.get("split_type")),
                    "participant_ids": participant_ids,
                    "custom_amounts": self._normalize_split_values(
                        item.get("custom_amounts")
                    ),
                    "percentages": self._normalize_split_values(
                        item.get("percentages")
                    ),
                    "sort_order": index,
                }
            )

            self._validate_split_configuration(processed_items[-1])

        return processed_items

    def _normalize_split_type(self, split_type: str | None) -> str:
        normalized = split_type or "equal"
        if normalized not in self._split_strategies:
            raise ValueError(f"Unsupported split type: {normalized}")
        return normalized

    def _normalize_split_values(self, raw_values: dict | None) -> dict[str, int] | None:
        if not raw_values:
            return None

        normalized: dict[str, int] = {}
        for member_id, value in raw_values.items():
            normalized[str(uuid.UUID(str(member_id)))] = int(value)
        return normalized

    def _validate_split_configuration(self, item: dict) -> None:
        participant_keys = {
            str(participant_id) for participant_id in item["participant_ids"]
        }
        split_type = item["split_type"]

        if split_type == "custom":
            custom_amounts = item["custom_amounts"] or {}
            if set(custom_amounts) != participant_keys:
                raise ValueError(
                    "Custom split amounts must be provided for each selected participant"
                )
            if any(amount < 0 for amount in custom_amounts.values()):
                raise ValueError("Custom split amounts cannot be negative")

        if split_type == "percentage":
            percentages = item["percentages"] or {}
            if set(percentages) != participant_keys:
                raise ValueError(
                    "Percentages must be provided for each selected participant"
                )
            if any(percentage < 0 for percentage in percentages.values()):
                raise ValueError("Percentages cannot be negative")

    def _calculate_line_shares(self, item: dict) -> dict[str, int]:
        participant_ids = [
            str(participant_id) for participant_id in item["participant_ids"]
        ]
        split_type = item["split_type"]
        strategy = self._split_strategies[split_type]
        config = None

        if split_type == "custom":
            config = {"amounts": item["custom_amounts"]}
        elif split_type == "percentage":
            config = {"percentages": item["percentages"]}

        return strategy.calculate(item["subtotal_amount"], participant_ids, config)

    def _normalize_cash_out_discount(
        self, discount_amount: int | None, processed_items: list[dict]
    ) -> int:
        normalized = int(discount_amount or 0)
        if normalized < 0:
            raise ValueError("Cash out discount_amount cannot be negative")

        max_discount = sum(item["amount"] for item in processed_items)
        if normalized > max_discount:
            raise ValueError(
                "Cash out discount_amount cannot exceed remaining total after line discounts"
            )

        return normalized

    def _calculate_cash_out_total(
        self, processed_items: list[dict], discount_amount: int
    ) -> int:
        return sum(item["amount"] for item in processed_items) - discount_amount

    def _apply_line_item_discounts_to_line_shares(
        self,
        processed_items: list[dict],
        line_shares_list: list[dict[str, int]],
    ) -> list[dict[str, int]]:
        adjusted_line_shares = []
        for item, line_shares in zip(processed_items, line_shares_list, strict=False):
            adjusted_line_shares.append(
                self._apply_cash_out_discount_to_line_shares(
                    [
                        {
                            member_id: share_amount
                            for member_id, share_amount in line_shares.items()
                        }
                    ],
                    item["discount_amount"],
                )[0]
            )
        return adjusted_line_shares

    def _apply_cash_out_discount_to_line_shares(
        self,
        line_shares_list: list[dict[str, int]],
        discount_amount: int,
    ) -> list[dict[str, int]]:
        if discount_amount == 0:
            return line_shares_list

        member_totals: dict[str, int] = {}
        for line_shares in line_shares_list:
            for member_id, share_amount in line_shares.items():
                member_totals[member_id] = (
                    member_totals.get(member_id, 0) + share_amount
                )

        gross_total = sum(member_totals.values())
        if gross_total <= 0:
            return line_shares_list

        member_adjustments: dict[str, int] = {}
        assigned_adjustment = 0
        ordered_member_ids = sorted(member_totals)
        for member_id in ordered_member_ids:
            member_adjustment = (
                member_totals[member_id] * discount_amount // gross_total
            )
            member_adjustments[member_id] = member_adjustment
            assigned_adjustment += member_adjustment

        remainder = discount_amount - assigned_adjustment
        step = 1 if remainder > 0 else -1
        while remainder != 0:
            for member_id in ordered_member_ids:
                if remainder == 0:
                    break
                member_adjustments[member_id] += step
                remainder -= step

        adjusted_line_shares = [
            {member_id: share_amount for member_id, share_amount in line_shares.items()}
            for line_shares in line_shares_list
        ]
        remaining_member_adjustments = dict(member_adjustments)
        for line_shares in adjusted_line_shares:
            for member_id in sorted(line_shares):
                adjustment = remaining_member_adjustments.get(member_id, 0)
                if adjustment == 0:
                    continue
                if adjustment > 0:
                    applied_adjustment = min(line_shares[member_id], adjustment)
                    line_shares[member_id] -= applied_adjustment
                else:
                    applied_adjustment = adjustment
                    line_shares[member_id] -= applied_adjustment
                remaining_member_adjustments[member_id] -= applied_adjustment

        return adjusted_line_shares

    def _line_items_from_cash_out(self, cash_out: CashOut) -> list[dict]:
        return [
            {
                "description": line_item.description,
                "quantity": line_item.quantity,
                "unit_price": line_item.unit_price,
                "subtotal_amount": line_item.quantity * line_item.unit_price,
                "discount_amount": line_item.discount_amount,
                "amount": line_item.amount,
                "split_type": "equal",
                "participant_ids": [split.member_id for split in line_item.splits],
                "custom_amounts": None,
                "percentages": None,
                "sort_order": line_item.sort_order,
            }
            for line_item in cash_out.line_items
        ]

    def _line_split_map(self, line_item: CashOutLineItem) -> dict[str, int]:
        return {str(split.member_id): split.share_amount for split in line_item.splits}

    async def _validate_tenant_members(
        self, tenant_id: uuid.UUID, member_ids: set[uuid.UUID]
    ) -> None:
        """Ensure all referenced members exist in the tenant."""
        if not member_ids:
            raise ValueError("At least one member must be assigned to the cash out")

        stmt = select(TenantMember.id).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.id.in_(member_ids),
        )
        result = await self.session.execute(stmt)
        found_ids = set(result.scalars().all())
        if found_ids != member_ids:
            raise ValueError("One or more cash out members do not belong to the tenant")

    def _get_affected_member_ids(self, cash_out: CashOut) -> list[uuid.UUID]:
        """Return all members whose balance depends on this cash out."""
        member_ids = {cash_out.paid_by}
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                member_ids.add(split.member_id)
        return list(member_ids)

    async def check_can_edit(self, cash_out: CashOut, member_id: uuid.UUID) -> None:
        """Check if a member is authorized to edit a cash out."""
        if cash_out.paid_by == member_id:
            return

        stmt = select(TenantMember).where(
            TenantMember.id == member_id,
            TenantMember.tenant_id == cash_out.tenant_id,
        )
        result = await self.session.execute(stmt)
        member = result.scalar_one_or_none()

        if not member:
            raise ValueError("Member not found")

        if member.role not in {"owner", "admin"}:
            raise ValueError(
                f"Member {member_id} is not authorized to edit this cash out"
            )

    async def transfer_ownership(
        self,
        cash_out_id: uuid.UUID,
        requester_member_id: uuid.UUID,
        new_paid_by: uuid.UUID,
    ) -> CashOut:
        """Transfer cash out ownership to another member."""
        cash_out = await self._get_with_details(cash_out_id)
        if not cash_out:
            raise ValueError(f"Cash out {cash_out_id} not found")

        await self.check_can_edit(cash_out, requester_member_id)

        await self._validate_tenant_members(cash_out.tenant_id, {new_paid_by})

        cash_out.paid_by = new_paid_by
        await self.session.flush()

        if cash_out.status == "closed":
            await self._sync_settlement_transfers(cash_out)
            for member_id in self._get_affected_member_ids(cash_out):
                await recalculate(self.session, member_id)

        return await self._get_with_details(cash_out.id)

    async def _sync_settlement_transfers(self, cash_out: CashOut) -> None:
        from app.tasks.queue import ArqQueue

        transfer_service = TransferService(self.session, queue=ArqQueue())
        existing_transfers = await transfer_service.list_for_cash_out(cash_out.id)

        # Get current split IDs
        current_split_ids: set[uuid.UUID] = set()
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                current_split_ids.add(split.id)

        # Cancel pending transfers whose splits no longer exist
        for transfer in existing_transfers:
            if (
                transfer.status == "pending"
                and transfer.split_id not in current_split_ids
            ):
                transfer.status = "cancelled"

        # Build mapping of existing transfers by split_id (BEFORE creating new ones)
        transfers_by_split: dict[uuid.UUID, Transfer] = {}
        for transfer in existing_transfers:
            if transfer.split_id:
                transfers_by_split[transfer.split_id] = transfer

        # Build set of split IDs that should have transfers (member != paid_by)
        active_split_ids: set[uuid.UUID] = set()

        # Create/update transfers for each split where member != paid_by
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                if split.member_id == cash_out.paid_by:
                    # Cancel any existing pending transfer for this split
                    # (member is now the payer, so they shouldn't owe money)
                    existing_transfer = transfers_by_split.get(split.id)
                    if existing_transfer and existing_transfer.status in (
                        "pending",
                        "progressing",
                    ):
                        existing_transfer.status = "cancelled"
                    continue

                active_split_ids.add(split.id)

                # Check if a pending transfer already exists for this split
                existing_transfer = transfers_by_split.get(split.id)
                if existing_transfer:
                    # Completed or partially-paid transfers are immutable - skip
                    if existing_transfer.status in ("completed", "partially_paid"):
                        continue

                    # Update pending transfer amount and to_member_id
                    existing_transfer.amount = split.share_amount
                    existing_transfer.to_member_id = cash_out.paid_by
                else:
                    # Create new transfer for this split
                    await transfer_service.create(
                        tenant_id=cash_out.tenant_id,
                        cash_out_id=cash_out.id,
                        from_id=split.member_id,
                        to_id=cash_out.paid_by,
                        amount=split.share_amount,
                        description=f"Settlement for {cash_out.title}",
                        created_by=cash_out.created_by,
                        status="pending",
                        settlement_method="bank_transfer",
                        source="manual",
                        split_id=split.id,
                        recalculate_balances=False,
                    )

        await self.session.flush()
