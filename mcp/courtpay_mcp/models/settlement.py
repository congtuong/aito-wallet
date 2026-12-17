"""SettlementBatch model aligned with the backend schema."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Table, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship

from courtpay_mcp.models.base import Base, BaseMixin

# Association table for M2M between settlement batches and transfers
settlement_batch_transfers = Table(
    "settlement_batch_transfers",
    Base.metadata,
    Column("settlement_batch_id", ForeignKey("settlement_batches.id", ondelete="CASCADE"), primary_key=True),
    Column("transfer_id", ForeignKey("transfers.id", ondelete="CASCADE"), primary_key=True),
)


class SettlementBatch(Base, BaseMixin):
    """Batch settlement for all debts between two members."""

    __tablename__ = "settlement_batches"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    from_member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"), index=True)
    to_member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"), index=True)
    total_amount: Mapped[int] = mapped_column(Integer)
    paid_amount: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    transfer_count: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String, default="pending", index=True)
    bank_config_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bank_configs.id"), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))

    transfers: Mapped[list["Transfer"]] = relationship(  # noqa: F821
        secondary=settlement_batch_transfers,
        lazy="selectin",
    )
