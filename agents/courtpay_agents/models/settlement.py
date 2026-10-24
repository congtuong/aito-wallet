"""Settlement models — mirrors backend/app/models/settlement.py.

Includes the `settlement_batch_transfers` association table. Used by manual
`/settle` command to create net-settlement batches and link synthetic transfers.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from courtpay_agents.models.base import Base, BaseMixin

# Many-to-many join table between SettlementBatch and Transfer.
settlement_batch_transfers = Table(
    "settlement_batch_transfers",
    Base.metadata,
    Column(
        "settlement_batch_id",
        ForeignKey("settlement_batches.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "transfer_id", ForeignKey("transfers.id", ondelete="CASCADE"), primary_key=True
    ),
)


class SettlementBatch(Base, BaseMixin):
    __tablename__ = "settlement_batches"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    from_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_members.id"), index=True
    )
    to_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_members.id"), index=True
    )
    total_amount: Mapped[int] = mapped_column(Integer)
    transfer_count: Mapped[int] = mapped_column(Integer)
    paid_amount: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String, default="pending", index=True)
    bank_config_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))

    @property
    def remaining_amount(self) -> int:
        return self.total_amount - self.paid_amount

    transfers: Mapped[list] = relationship(
        "Transfer",
        secondary=settlement_batch_transfers,
        lazy="selectin",
    )
