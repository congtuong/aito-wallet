from __future__ import annotations

import uuid

from datetime import datetime

from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from courtpay.models.base import Base, BaseMixin


class CashOut(Base, BaseMixin):
    __tablename__ = "cash_outs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    paid_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    title: Mapped[str] = mapped_column(String)
    category: Mapped[str] = mapped_column(
        String
    )  # booking, ministop, coaching, equipment, other
    total_amount: Mapped[int] = mapped_column(Integer)
    discount_amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(
        String, default="pending_approval"
    )  # pending_approval, closed, cancelled (legacy: open)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    line_items: Mapped[list[CashOutLineItem]] = relationship(
        back_populates="cash_out",
        cascade="all, delete-orphan",
        order_by="CashOutLineItem.sort_order",
    )
    approvals: Mapped[list[CashOutApproval]] = relationship(
        back_populates="cash_out",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    @property
    def voter_ids(self) -> list[uuid.UUID]:
        """Members with a non-zero share — the only members who may vote."""
        voters = {
            split.member_id
            for line_item in self.line_items
            for split in line_item.splits
            if split.member_id is not None and split.share_amount > 0
        }
        return list(voters)

    @property
    def approvals_required(self) -> int:
        """Strict majority of the voters: ``n // 2 + 1``."""
        count = len(self.voter_ids)
        return count // 2 + 1 if count else 0

    @property
    def approvals_count(self) -> int:
        return sum(1 for approval in self.approvals if approval.decision == "approve")

    @property
    def rejections_count(self) -> int:
        return sum(1 for approval in self.approvals if approval.decision == "reject")


class CashOutLineItem(Base, BaseMixin):
    __tablename__ = "cash_out_line_items"

    cash_out_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cash_outs.id", ondelete="CASCADE")
    )
    description: Mapped[str] = mapped_column(String(500))
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=1)
    unit_price: Mapped[int] = mapped_column(Integer)
    discount_amount: Mapped[int] = mapped_column(Integer, default=0)
    amount: Mapped[int] = mapped_column(Integer)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    cash_out: Mapped[CashOut] = relationship(back_populates="line_items")
    splits: Mapped[list[CashOutLineSplit]] = relationship(
        back_populates="line_item",
        cascade="all, delete-orphan",
        order_by="CashOutLineSplit.member_id",
    )


class CashOutLineSplit(Base, BaseMixin):
    __tablename__ = "cash_out_line_splits"
    __table_args__ = (
        CheckConstraint(
            "slot_count >= 1 AND slot_count <= 1000",
            name="ck_cash_out_line_splits_slot_count",
        ),
    )

    cash_out_line_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cash_out_line_items.id", ondelete="CASCADE"), index=True
    )
    member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), index=True, nullable=True
    )
    share_amount: Mapped[int] = mapped_column(Integer)
    slot_count: Mapped[int] = mapped_column(
        Integer, default=1, server_default="1", nullable=False
    )
    line_item: Mapped[CashOutLineItem] = relationship(back_populates="splits")
    # The target is a string, not an import: ``Transfer`` points back
    # here, and importing it would make the two model modules a cycle.
    # SQLAlchemy resolves the name from the registry at mapper setup.
    transfer: Mapped["Transfer | None"] = relationship(  # noqa: F821
        "Transfer", back_populates="split", lazy="selectin"
    )


class CashOutApproval(Base, BaseMixin):
    """One participant's decision on a pending cash-out.

    A row exists only while the member has voted; changing the decision
    updates the row. The unique pair makes the final-vote race idempotent.
    """

    __tablename__ = "cash_out_approvals"
    __table_args__ = (
        UniqueConstraint(
            "cash_out_id", "member_id", name="uq_cash_out_approvals_member"
        ),
    )

    cash_out_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("cash_outs.id", ondelete="CASCADE"), index=True
    )
    member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_members.id", ondelete="CASCADE"), index=True
    )
    decision: Mapped[str] = mapped_column(String)  # approve | reject

    cash_out: Mapped[CashOut] = relationship(back_populates="approvals")
