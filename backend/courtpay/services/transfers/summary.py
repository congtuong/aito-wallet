"""Reading a tenant's transfers and debt totals."""

from __future__ import annotations

import uuid
from sqlalchemy import func, select, or_
from sqlalchemy.orm import aliased
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer


def _summary_cache_key(tenant_id: uuid.UUID, member_id: uuid.UUID | None) -> str:
    """Build the cache key of a tenant's (optionally member-scoped) summary."""
    return f"tenant:{tenant_id}:member:{member_id or 'none'}:summary"


class TransferSummaryMixin:
    """Reading a tenant's transfers and debt totals."""

    async def get_debt_summary(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID | None = None,
    ) -> dict:
        """Get aggregated debt summary across all transfers."""
        cache_key = _summary_cache_key(tenant_id, member_id)
        cached_val = await self._get_cached_summary(cache_key)
        if cached_val is not None:
            return cached_val

        statuses = ["pending", "progressing", "partially_paid"]

        (
            total_remaining,
            pending_count,
            partially_paid_count,
            progressing_count,
        ) = await self._fetch_debt_counts(tenant_id, statuses)

        my_remaining, my_credit, my_balance = await self._fetch_member_totals(
            tenant_id, member_id, statuses
        )

        summary = {
            "total_pending_amount": total_remaining,
            "total_remaining_amount": total_remaining,
            "pending_count": pending_count,
            "progressing_count": progressing_count,
            "partially_paid_count": partially_paid_count,
            "my_pending_amount": my_remaining,
            "my_remaining_amount": my_remaining,
            "my_credit": my_credit,
            "my_balance": my_balance,
        }

        await self._set_cached_summary(cache_key, summary)

        return summary

    async def _get_cached_summary(self, cache_key: str) -> dict | None:
        """Read the cached summary for the key, if the cache is enabled."""
        if not self.cache:
            return None
        cached_val = await self.cache.get(cache_key)
        if cached_val is None:
            return None
        return cached_val

    async def _set_cached_summary(self, cache_key: str, summary: dict) -> None:
        """Store the summary in the cache, if the cache is enabled."""
        if self.cache:
            await self.cache.set(cache_key, summary, expire=600)

    async def _fetch_debt_counts(
        self,
        tenant_id: uuid.UUID,
        statuses: list[str],
    ) -> tuple[int, int, int, int]:
        """Aggregate the pending amount and the per-status transfer counts."""
        # Total pending/partial amount and counts
        pending_stmt = select(
            func.coalesce(func.sum(Transfer.amount - Transfer.paid_amount), 0),
            func.count(),
        ).where(
            Transfer.tenant_id == tenant_id,
            Transfer.status.in_(statuses),
        )
        total_remaining, pending_count = (
            await self.session.execute(pending_stmt)
        ).one()

        # Partially-paid count
        partially_paid_stmt = select(func.count()).where(
            Transfer.tenant_id == tenant_id,
            Transfer.status == "partially_paid",
        )
        partially_paid_count = (
            await self.session.execute(partially_paid_stmt)
        ).scalar()

        # Progressing count
        progressing_stmt = select(func.count()).where(
            Transfer.tenant_id == tenant_id,
            Transfer.status == "progressing",
        )
        progressing_count = (await self.session.execute(progressing_stmt)).scalar()

        return total_remaining, pending_count, partially_paid_count, progressing_count

    async def _fetch_member_totals(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID | None,
        statuses: list[str],
    ) -> tuple[int, int]:
        """Fetch the member's remaining debt and credit."""
        my_remaining = 0
        my_credit = 0
        my_balance = 0
        if member_id:
            my_stmt = select(
                func.coalesce(func.sum(Transfer.amount - Transfer.paid_amount), 0)
            ).where(
                Transfer.tenant_id == tenant_id,
                Transfer.status.in_(statuses),
                Transfer.from_member_id == member_id,
            )
            my_remaining = (await self.session.execute(my_stmt)).scalar()
            from courtpay.services.members.balance import recalculate

            my_balance = await recalculate(self.session, member_id)
            my_credit = max(my_balance, 0)
        return my_remaining, my_credit, my_balance

    async def list(
        self,
        tenant_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        search: str | None = None,
    ) -> tuple[list[Transfer], int]:
        """
        List all transfers for a tenant.

        Args:
            tenant_id: Tenant UUID
            search: Optional search string to filter by member name

        Returns:
            Tuple of (List of Transfer instances, total count)
        """
        stmt = select(Transfer).where(Transfer.tenant_id == tenant_id)
        if status:
            stmt = stmt.where(Transfer.status == status)
        if search:
            Sender = aliased(TenantMember)
            Receiver = aliased(TenantMember)
            stmt = (
                stmt.outerjoin(Sender, Transfer.from_member_id == Sender.id)
                .outerjoin(Receiver, Transfer.to_member_id == Receiver.id)
                .where(
                    or_(
                        Sender.name.ilike(f"%{search}%"),
                        Receiver.name.ilike(f"%{search}%"),
                        Transfer.description.ilike(f"%{search}%"),
                    )
                )
            )
        # ``created_at`` is the *transaction* timestamp, so every transfer
        # written in one transaction carries the same value. Without a
        # tie-break the order of those rows is arbitrary — and offset
        # pagination over an arbitrary order can show a row twice or skip
        # it entirely. The primary key breaks the tie deterministically.
        stmt = stmt.order_by(Transfer.created_at.desc(), Transfer.id.desc())
        return await self.repo.get_paginated(stmt=stmt, page=page, page_size=page_size)

    async def list_for_member(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        search: str | None = None,
    ) -> tuple[list[Transfer], int]:
        """List transfers where the member is either sender or receiver."""
        stmt = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            (Transfer.from_member_id == member_id)
            | (Transfer.to_member_id == member_id),
        )
        if status:
            stmt = stmt.where(Transfer.status == status)
        if search:
            Sender = aliased(TenantMember)
            Receiver = aliased(TenantMember)
            stmt = (
                stmt.outerjoin(Sender, Transfer.from_member_id == Sender.id)
                .outerjoin(Receiver, Transfer.to_member_id == Receiver.id)
                .where(
                    or_(
                        Sender.name.ilike(f"%{search}%"),
                        Receiver.name.ilike(f"%{search}%"),
                        Transfer.description.ilike(f"%{search}%"),
                    )
                )
            )
        # Same tie-break as ``list`` — see the note there.
        stmt = stmt.order_by(Transfer.created_at.desc(), Transfer.id.desc())
        return await self.repo.get_paginated(stmt=stmt, page=page, page_size=page_size)

    async def list_for_cash_out(self, cash_out_id: uuid.UUID) -> list[Transfer]:
        stmt = select(Transfer).where(Transfer.cash_out_id == cash_out_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
