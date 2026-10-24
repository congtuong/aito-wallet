"""Pure debt calculation service.

Follows SRP: only calculates net debts, does not create settlements
or perform side effects.
"""

from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.schemas.debt import NetDebtPair


class DebtCalculationService:
    """Service for calculating pairwise net debts between members."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_pairwise_net_debts(self, tenant_id: uuid.UUID) -> list[NetDebtPair]:
        """Compute net pending debt for each unordered member pair.

        For each pair (A, B):
            net = sum(A->B pending) - sum(B->A pending)

        Returns a NetDebtPair for each pair with a positive net amount,
        where from_member is the debtor and to_member is the creditor.

        Args:
            tenant_id: Tenant to compute debts for.

        Returns:
            List of NetDebtPair with net_amount > 0.
        """
        directed = await self._fetch_directed_amounts(tenant_id)

        net_debts: list[NetDebtPair] = []
        seen_pairs: set[tuple[uuid.UUID, uuid.UUID]] = set()

        for (from_id, to_id), amount in list(directed.items()):
            if (from_id, to_id) in seen_pairs:
                continue

            reverse = directed.get((to_id, from_id), 0)
            net = amount - reverse

            seen_pairs.add((from_id, to_id))
            seen_pairs.add((to_id, from_id))

            if net == 0:
                # balanced, skip
                continue

            net_debts.append(await self._build_net_pair(from_id, to_id, net))

        return net_debts

    async def _fetch_directed_amounts(
        self, tenant_id: uuid.UUID
    ) -> dict[tuple[uuid.UUID, uuid.UUID], int]:
        """Aggregate pending amounts per directed (from, to) member pair."""
        stmt = (
            select(
                Transfer.from_member_id,
                Transfer.to_member_id,
                func.sum(Transfer.amount - Transfer.paid_amount).label("total_amount"),
            )
            .where(
                Transfer.tenant_id == tenant_id,
                Transfer.from_member_id.is_not(None),
                Transfer.status.in_(["pending", "progressing", "partially_paid"]),
            )
            .group_by(Transfer.from_member_id, Transfer.to_member_id)
        )
        result = await self.session.execute(stmt)
        rows = result.all()

        directed: dict[tuple[uuid.UUID, uuid.UUID], int] = defaultdict(int)
        for row in rows:
            directed[(row.from_member_id, row.to_member_id)] = row.total_amount
        return directed

    async def _build_net_pair(
        self, from_id: uuid.UUID, to_id: uuid.UUID, net: int
    ) -> NetDebtPair:
        """Build the pair, flipping direction when the net is negative."""
        if net > 0:
            return await self._build_pair(from_id, to_id, net)
        return await self._build_pair(to_id, from_id, -net)

    async def _build_pair(
        self, from_id: uuid.UUID, to_id: uuid.UUID, net_amount: int
    ) -> NetDebtPair:
        """Build a ``NetDebtPair`` with the member names resolved."""
        debtor = await self.session.get(TenantMember, from_id)
        creditor = await self.session.get(TenantMember, to_id)
        return NetDebtPair(
            from_member_id=from_id,
            to_member_id=to_id,
            from_member_name=debtor.name if debtor else "Unknown",
            to_member_name=creditor.name if creditor else "Unknown",
            net_amount=net_amount,
        )
