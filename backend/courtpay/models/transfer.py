from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from courtpay.models.base import Base, BaseMixin


class Transfer(Base, BaseMixin):
    __tablename__ = "transfers"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    cash_out_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cash_outs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    from_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    to_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    amount: Mapped[int] = mapped_column(Integer)
    paid_amount: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String, default="completed", index=True)

    @property
    def remaining_amount(self) -> int:
        return self.amount - self.paid_amount

    settlement_method: Mapped[str] = mapped_column(String, default="manual")
    source: Mapped[str] = mapped_column(String, default="manual")
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    settled_by_webhook_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    split_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cash_out_line_splits.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    split: Mapped["CashOutLineSplit | None"] = relationship(  # noqa: F821
        "CashOutLineSplit", back_populates="transfer", lazy="selectin"
    )
    # The member targets are strings, not imports: importing
    # ``TenantMember`` here would make the model modules depend on each
    # other, and every chain through them a level deeper. SQLAlchemy
    # resolves the names from the registry at mapper setup.
    from_member: Mapped["TenantMember"] = relationship(  # noqa: F821
        "TenantMember", foreign_keys=[from_member_id], lazy="selectin"
    )
    to_member: Mapped["TenantMember"] = relationship(  # noqa: F821
        "TenantMember", foreign_keys=[to_member_id], lazy="selectin"
    )
    # The expense a settlement transfer was split from. Loaded eagerly with
    # the row: the member dashboard names the expense behind every debt, and
    # a lazy load per transfer would be an N+1 on the debt-pairs response.
    cash_out: Mapped["CashOut | None"] = relationship(  # noqa: F821
        "CashOut", foreign_keys=[cash_out_id], lazy="selectin"
    )
