"""Reading a tenant's settlements.

The queries that list the pairs, the batches and their members.
"""

import uuid
from sqlalchemy import or_, select
from courtpay.models.settlement import SettlementBatch
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.notifications.outbox import NotificationOutbox


def _transfer_to_payload(t: Transfer) -> dict:
    """Serialize a transfer for the debt-pairs response."""
    return {
        "id": t.id,
        "amount": t.amount,
        "paid_amount": t.paid_amount,
        "remaining_amount": t.amount - t.paid_amount,
        "description": t.description,
        "status": t.status,
        "created_at": t.created_at,
        "cash_out_id": t.cash_out_id,
        "cash_out_title": t.cash_out.title if t.cash_out else None,
    }


def _build_pair_summary(
    cp_id: uuid.UUID,
    transfers: list[Transfer],
    member: TenantMember | None,
) -> dict:
    """Build the aggregated summary for one counterparty."""
    transfers_data = [_transfer_to_payload(t) for t in transfers]
    total = sum(t.amount for t in transfers)
    paid = sum(t.paid_amount for t in transfers)
    return {
        "counterparty_id": cp_id,
        "counterparty_name": member.name if member else "Unknown",
        "total_amount": total,
        "paid_amount": paid,
        "remaining_amount": total - paid,
        "transfer_count": len(transfers),
        "transfers": transfers_data,
    }


class SettlementQueriesMixin:
    """Reading a tenant's settlements."""

    async def _fetch_pairs_with_transfers(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        direction: str,
    ) -> list[dict]:
        """Aggregate transfers by counterparty for one side of a member's debts.

        direction='owed' → member is debtor (Transfer.from_member_id == member_id)
        direction='owed_by' → member is creditor (Transfer.to_member_id == member_id)

        Returns list of dicts with: counterparty_id, counterparty_name, totals,
        and the underlying transfers.
        """
        if direction == "owed":
            counterparty_col = Transfer.to_member_id
            member_filter = Transfer.from_member_id == member_id
        else:
            counterparty_col = Transfer.from_member_id
            member_filter = Transfer.to_member_id == member_id

        stmt = (
            select(Transfer)
            .where(
                Transfer.tenant_id == tenant_id,
                member_filter,
                Transfer.from_member_id.isnot(None),
                Transfer.status.in_(["pending", "progressing", "partially_paid"]),
            )
            .order_by(Transfer.created_at.desc(), Transfer.id.desc())
        )
        rows = (await self.session.execute(stmt)).scalars().all()

        grouped: dict[uuid.UUID, list[Transfer]] = {}
        for t in rows:
            cp_id = getattr(t, counterparty_col.key)
            grouped.setdefault(cp_id, []).append(t)

        pairs: list[dict] = []
        for cp_id, transfers in grouped.items():
            member = await self.session.get(TenantMember, cp_id)
            pairs.append(_build_pair_summary(cp_id, transfers, member))
        # Sort by remaining desc so biggest debts surface first
        pairs.sort(key=lambda p: p["remaining_amount"], reverse=True)
        return pairs

    async def get_credit_pairs(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> list[dict]:
        """Get aggregated debts grouped by debtor where this member is the creditor."""
        return await self._fetch_pairs_with_transfers(
            tenant_id, member_id, direction="owed_by"
        )

    async def get_debt_pairs(
        self, tenant_id: uuid.UUID, member_id: uuid.UUID
    ) -> list[dict]:
        """Get aggregated debts grouped by creditor for a member.

        Returns list of dicts with: to_member_id, to_member_name, total_amount,
        paid_amount, remaining_amount, transfer_count, transfers. Includes
        pending, progressing, and partially_paid transfers where the member is
        the debtor. Excludes topup transfers (from_member_id IS NULL).
        """
        raw = await self._fetch_pairs_with_transfers(
            tenant_id, member_id, direction="owed"
        )
        # Re-key to legacy shape used by the existing /debt-pairs endpoint and
        # by the response converter in the router.
        return [
            {
                "to_member_id": p["counterparty_id"],
                "to_member_name": p["counterparty_name"],
                "total_amount": p["total_amount"],
                "paid_amount": p["paid_amount"],
                "remaining_amount": p["remaining_amount"],
                "transfer_count": p["transfer_count"],
                "transfers": p["transfers"],
            }
            for p in raw
        ]

    async def list_batches(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID | None = None,
        status: str | None = None,
    ) -> list[SettlementBatch]:
        """List settlement batches for a tenant with optional filters.

        Args:
            tenant_id: Tenant to list batches for
            member_id: Optional filter — batches where member is from or to
            status: Optional filter — batch status (pending, paid, cancelled)

        Returns:
            List of batches ordered by created_at descending
        """
        query = select(SettlementBatch).where(SettlementBatch.tenant_id == tenant_id)
        if member_id:
            query = query.where(
                or_(
                    SettlementBatch.from_member_id == member_id,
                    SettlementBatch.to_member_id == member_id,
                )
            )
        if status:
            query = query.where(SettlementBatch.status == status)
        query = query.order_by(
            SettlementBatch.created_at.desc(), SettlementBatch.id.desc()
        )
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_batch_for_tenant(
        self, batch_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> SettlementBatch | None:
        """Fetch a batch by id, scoped to a tenant. Returns None if missing."""
        batch = await self.session.get(SettlementBatch, batch_id)
        if batch is None or batch.tenant_id != tenant_id:
            return None
        return batch

    async def get_batch_with_members(
        self, batch_id: uuid.UUID, tenant_id: uuid.UUID
    ) -> tuple[SettlementBatch, TenantMember | None, TenantMember | None] | None:
        """Fetch a batch + its from/to members, tenant-scoped. None if missing."""
        batch = await self.get_batch_for_tenant(batch_id, tenant_id)
        if batch is None:
            return None
        from_member = await self.session.get(TenantMember, batch.from_member_id)
        to_member = await self.session.get(TenantMember, batch.to_member_id)
        return batch, from_member, to_member

    async def list_batches_with_member_names(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID | None,
        status: str | None = None,
    ) -> list[tuple[SettlementBatch, str, str]]:
        """List batches with from/to member names hydrated in one query pass.

        Returns tuples of ``(batch, from_member_name, to_member_name)``.
        Empty strings when member is missing.
        """
        batches = await self.list_batches(tenant_id, member_id=member_id, status=status)
        if not batches:
            return []
        name_map = await self._fetch_member_name_map(batches)
        return [
            (
                batch,
                name_map.get(batch.from_member_id, ""),
                name_map.get(batch.to_member_id, ""),
            )
            for batch in batches
        ]

    async def _fetch_member_name_map(
        self, batches: list[SettlementBatch]
    ) -> dict[uuid.UUID, str]:
        """Resolve the display names of every member referenced by the batches."""
        member_ids = {b.from_member_id for b in batches} | {
            b.to_member_id for b in batches
        }
        stmt = select(TenantMember.id, TenantMember.name).where(
            TenantMember.id.in_(member_ids)
        )
        return {row[0]: row[1] for row in (await self.session.execute(stmt)).all()}

    async def _notify(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        type: str,
        title: str,
        message: str,
        metadata: dict | None = None,
    ) -> None:
        """Enqueue a notification through the outbox."""
        await NotificationOutbox(self.session).enqueue(
            tenant_id=tenant_id,
            member_id=member_id,
            type=type,
            title=title,
            message=message,
            notif_metadata=metadata,
            channels=("in_app", "telegram", "email"),
        )

    @staticmethod
    def _remaining_transfer_amount(batch: SettlementBatch) -> int:
        """Sum the remaining amount of the batch's still-open transfers."""
        return sum(
            t.remaining_amount
            for t in (batch.transfers or [])
            if t.status in ("pending", "progressing", "partially_paid")
        )
