"""Reading cash-outs."""

from __future__ import annotations

import uuid
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload
from courtpay.shared.roles import is_staff
from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.models.event import Event
from courtpay.models.tenant_member import TenantMember


class CashOutQueriesMixin:
    """Reading cash-outs."""

    @staticmethod
    def can_view(cash_out: CashOut, member: TenantMember) -> bool:
        """Whether *member* may read this cash out's detail.

        Mirrors the list endpoint's participant scoping. Reading one
        expense by id must not be a wider door than listing it: staff see
        the tenant, everyone else sees what they created, paid for, or
        share in.
        """
        if is_staff(member.role):
            return True
        if member.id in (cash_out.paid_by, cash_out.created_by):
            return True
        return any(
            split.member_id == member.id
            for line_item in cash_out.line_items
            for split in line_item.splits
        )

    async def get(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out by ID."""
        stmt = select(CashOut).where(CashOut.id == cash_out_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_participants(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out with line items and line-level splits."""
        return await self._get_with_details(cash_out_id)

    async def _get_with_details(self, cash_out_id: uuid.UUID) -> CashOut | None:
        """Get a cash out with nested line items and split rows."""
        stmt = (
            select(CashOut)
            .where(CashOut.id == cash_out_id)
            .options(
                selectinload(CashOut.line_items).selectinload(CashOutLineItem.splits),
                selectinload(CashOut.approvals),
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
        member_id: uuid.UUID | None = None,
        title_search: str | None = None,
        exclude_status: list[str] | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[CashOut], int]:
        """List cash outs with optional filters.

        ``member_id`` scopes the result to expenses the member created, paid
        for, or has a split in. Routers pass it for non-admin roles so a
        member cannot read the whole group's expenses.
        """
        stmt = (
            select(CashOut)
            .where(CashOut.tenant_id == tenant_id)
            .options(
                selectinload(CashOut.line_items).selectinload(CashOutLineItem.splits),
                selectinload(CashOut.approvals),
            )
        )

        if status:
            stmt = stmt.where(CashOut.status == status)
        if exclude_status:
            stmt = stmt.where(CashOut.status.not_in(exclude_status))
        if category:
            stmt = stmt.where(CashOut.category == category)
        if paid_by:
            stmt = stmt.where(CashOut.paid_by == paid_by)
        if title_search:
            stmt = stmt.where(CashOut.title.ilike(f"%{title_search}%"))
        if member_id:
            split_cash_out_ids = (
                select(CashOutLineItem.cash_out_id)
                .join(
                    CashOutLineSplit,
                    CashOutLineSplit.cash_out_line_item_id == CashOutLineItem.id,
                )
                .where(CashOutLineSplit.member_id == member_id)
            )
            stmt = stmt.where(
                or_(
                    CashOut.paid_by == member_id,
                    CashOut.created_by == member_id,
                    CashOut.id.in_(split_cash_out_ids),
                )
            )

        stmt = stmt.order_by(CashOut.created_at.desc(), CashOut.id.desc())
        return await self.repo.get_paginated(stmt=stmt, page=page, page_size=page_size)

    def _get_affected_member_ids(self, cash_out: CashOut) -> list[uuid.UUID]:
        """Return all members whose balance depends on this cash out."""
        member_ids = {cash_out.paid_by}
        for line_item in cash_out.line_items:
            for split in line_item.splits:
                member_ids.add(split.member_id)
        return list(member_ids)

    async def check_can_edit(self, cash_out: CashOut, member_id: uuid.UUID) -> None:
        """Check if a member is authorized to edit a cash out."""
        if cash_out.paid_by == member_id or cash_out.created_by == member_id:
            return

        stmt = select(TenantMember).where(
            TenantMember.id == member_id,
            TenantMember.tenant_id == cash_out.tenant_id,
        )
        result = await self.session.execute(stmt)
        member = result.scalar_one_or_none()

        if not member:
            raise ValueError("Member not found")

        host_stmt = select(Event.id).where(
            Event.cash_out_id == cash_out.id,
            Event.created_by_member_id == member_id,
        )
        if (await self.session.execute(host_stmt)).scalar_one_or_none() is not None:
            return

        if not is_staff(member.role):
            raise ValueError(
                f"Member {member_id} is not authorized to edit this cash out"
            )
