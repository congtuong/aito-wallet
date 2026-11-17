"""The settlement transfers of a cash-out.

Creating, updating and cancelling the transfers that settle what each
member owes, and the QR the payer shares.
"""

import uuid

from courtpay.models.cash_out import CashOut
from courtpay.services.transfers.port import SqlTransferReads, new_transfer_service
from courtpay.shared.locks import lock_pair


class CashOutTransfersMixin:
    """The settlement transfers of a cash-out."""

    async def _load_transfers_by_debtor(self, cash_out: CashOut) -> dict:
        """Load the cash out's settlement transfers, keyed by debtor."""
        from sqlalchemy import select

        from courtpay.models.transfer import Transfer

        transfer_stmt = select(Transfer).where(
            Transfer.cash_out_id == cash_out.id,
            Transfer.to_member_id == cash_out.paid_by,
            Transfer.from_member_id.isnot(None),
        )
        rows = (await self.session.execute(transfer_stmt)).scalars().all()
        status_rank = {
            "pending": 4,
            "progressing": 3,
            "partially_paid": 2,
            "completed": 1,
            "cancelled": 0,
            "rejected": 0,
        }
        by_debtor = {}
        for transfer in rows:
            current = by_debtor.get(transfer.from_member_id)
            candidate_rank = (
                status_rank.get(transfer.status, 0),
                transfer.split_id is None,
                transfer.created_at.timestamp() if transfer.created_at else 0,
            )
            if current is None:
                by_debtor[transfer.from_member_id] = transfer
                continue
            current_rank = (
                status_rank.get(current.status, 0),
                current.split_id is None,
                current.created_at.timestamp() if current.created_at else 0,
            )
            if candidate_rank > current_rank:
                by_debtor[transfer.from_member_id] = transfer
        return by_debtor

    async def _build_share_qr(
        self,
        tenant_id: uuid.UUID,
        transfer: "Transfer | None",  # noqa: F821
        amount: int,
    ) -> tuple[str | None, dict | None]:
        """Build a VietQR payload for one debtor's outstanding amount.

        Bank resolution is the same chain the settlement page uses: explicit
        config → tenant default → creditor's personal bank → any tenant config.
        A payer who saved bank details in their profile is therefore
        configured even when the tenant has no default account.

        The QR `content` stays transfer-specific — ``BM{transfer.id.hex.upper()}``
        — so a matching bank transfer is reconciled to this exact Transfer by
        the sepay webhook. Settlement batch content would not match.
        """
        if transfer is None or amount <= 0:
            return None, None

        from courtpay.services.payments.bankqr import (
            build_bank_qr_payload,
            transfer_content,
        )
        from courtpay.services.settlements.bank_resolution import (
            resolve_settlement_bank_details,
        )

        (
            bank_bin,
            bank_account_number,
            bank_account_name,
        ) = await resolve_settlement_bank_details(
            self.session,
            tenant_id=tenant_id,
            creditor_member_id=transfer.to_member_id,
        )
        if not bank_bin or not bank_account_number:
            return None, None

        content = transfer_content(transfer.id)
        qr_payload = build_bank_qr_payload(
            bank_bin,
            bank_account_number,
            amount,
            content,
            bank_account_name=bank_account_name,
        )
        bank_details = {
            "bank_bin": bank_bin,
            "bank_account_number": bank_account_number,
            "bank_account_name": bank_account_name,
        }
        return qr_payload, bank_details

    def _cancel_pending_transfers(self, transfers: list) -> None:
        """Withdraw the outstanding settlement transfers."""
        for transfer in transfers:
            if transfer.status in ("pending", "progressing"):
                transfer.status = "cancelled"

    def _assert_no_settled_transfers(self, transfers: list, message: str) -> None:
        """Raise when any transfer has already settled (fully or partly)."""
        if any(
            transfer.status in ("completed", "partially_paid") for transfer in transfers
        ):
            raise ValueError(message)

    async def _sync_settlement_transfers(
        self, cash_out: CashOut, *, notify_debtors: bool = False
    ) -> None:
        """Rebuild one settlement transfer per debtor.

        Multiple line items may give the same member several splits; the debt
        is the sum of those splits, so it is represented by one transfer. The
        aggregate transfer has ``split_id=None``; its ``cash_out_id`` is what
        marks it as an expense obligation.
        """
        from courtpay.tasks.queue import ArqQueue

        transfer_service = new_transfer_service(
            self.session, queue=ArqQueue(), cache=self.cache
        )
        existing_transfers = await SqlTransferReads(self.session).list_for_cash_out(
            cash_out.id
        )

        shares = {
            row["member_id"]: row["share_amount"]
            for row in self.get_member_shares(cash_out)
            if row["member_id"] != cash_out.paid_by and row["share_amount"] > 0
        }

        settled_pairs = {
            (transfer.from_member_id, transfer.to_member_id)
            for transfer in existing_transfers
            if transfer.status in ("completed", "partially_paid")
        }

        # Pick one live transfer per debtor. Prefer an already-aggregated
        # transfer (split_id is NULL) over legacy per-split rows.
        candidate_by_pair = {}
        for transfer in existing_transfers:
            if transfer.status in ("completed", "partially_paid"):
                continue
            pair = (transfer.from_member_id, transfer.to_member_id)
            expected = (
                transfer.from_member_id in shares
                and transfer.to_member_id == cash_out.paid_by
            )
            if expected and pair in settled_pairs:
                # A partly/completely settled legacy group is left untouched:
                # a sibling pending row still represents unpaid debt.
                continue
            if not expected:
                self._cancel_unowed_transfer(transfer)
                continue

            chosen = candidate_by_pair.get(pair)
            if chosen is None or (
                chosen.split_id is not None and transfer.split_id is None
            ):
                if chosen is not None:
                    self._cancel_unowed_transfer(chosen)
                candidate_by_pair[pair] = transfer
            else:
                self._cancel_unowed_transfer(transfer)

        for member_id, share in shares.items():
            pair = (member_id, cash_out.paid_by)
            existing_transfer = candidate_by_pair.get(pair)

            if existing_transfer is not None:
                if existing_transfer.status in ("completed", "partially_paid"):
                    continue
                existing_transfer.amount = share
                existing_transfer.to_member_id = cash_out.paid_by
                # This row now covers every split for this debtor.
                existing_transfer.split_id = None
                self._reactivate_withdrawn_transfer(existing_transfer)
                continue

            if pair in settled_pairs:
                # A settled legacy transfer already covers this debt; do not
                # create a second obligation for the same member.
                continue

            await lock_pair(
                self.session, cash_out.tenant_id, member_id, cash_out.paid_by
            )
            await transfer_service.create(
                tenant_id=cash_out.tenant_id,
                cash_out_id=cash_out.id,
                from_id=member_id,
                to_id=cash_out.paid_by,
                amount=share,
                description=f"Settlement for {cash_out.title}",
                created_by=cash_out.created_by,
                status="pending",
                settlement_method="bank_transfer",
                source="manual",
                split_id=None,
                recalculate_balances=False,
                log_creation=False,
                notify_debtor=False,
            )

        await self.session.flush()

        await self._sync_debtor_batches(
            cash_out, transfer_service, notify=notify_debtors
        )

    async def _sync_debtor_batches(
        self, cash_out: CashOut, transfer_service, *, notify: bool
    ) -> None:
        """Reconcile each debtor's batch, and tell them once when asked.

        Debt is created per split, so notifying inside the creation loop sent
        one message per line item — with a batch total that grew between
        messages. One message, using the debtor's aggregate share, is the
        truthful version.
        """
        shares = {
            row["member_id"]: row["share_amount"]
            for row in self.get_member_shares(cash_out)
        }
        for member_id, share in shares.items():
            if member_id == cash_out.paid_by or share <= 0:
                continue
            from courtpay.services.settlements.port import auto_net_pair

            net_batch = await auto_net_pair(
                self.session,
                tenant_id=cash_out.tenant_id,
                from_member_id=member_id,
                to_member_id=cash_out.paid_by,
                created_by=cash_out.created_by or member_id,
            )
            if net_batch is not None:
                continue
            if not notify:
                await transfer_service.refresh_settlement_batch(
                    tenant_id=cash_out.tenant_id,
                    from_id=member_id,
                    to_id=cash_out.paid_by,
                    created_by=cash_out.created_by,
                )
                continue
            await transfer_service.notify_debtor_batch_settlement(
                tenant_id=cash_out.tenant_id,
                from_id=member_id,
                to_id=cash_out.paid_by,
                transfer_amount=share,
                transfer_desc=f"Settlement for {cash_out.title}",
                created_by=cash_out.created_by,
            )

    def _cancel_unowed_transfer(self, existing_transfer) -> None:
        """Cancel the transfer of a split that owes nothing.

        Either the member is now the payer, or rounding left them a zero share
        on a bill smaller than the group.
        """
        if existing_transfer and existing_transfer.status in (
            "pending",
            "progressing",
        ):
            existing_transfer.status = "cancelled"

    def _reactivate_withdrawn_transfer(self, existing_transfer) -> None:
        """Make a withdrawn transfer owed again when no money moved through it."""
        # A transfer that was withdrawn (the cash out was
        # reopened, or the payer changed) becomes owed again
        # once the cash out is closed. Reactivate it — but
        # only when no money ever moved through it, so a
        # settled transfer is never resurrected.
        if (
            existing_transfer.status == "cancelled"
            and existing_transfer.paid_amount == 0
            and existing_transfer.completed_at is None
        ):
            existing_transfer.status = "pending"
