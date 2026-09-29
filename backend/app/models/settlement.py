from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Table, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, BaseMixin

if TYPE_CHECKING:
    from app.models.tenant_member import TenantMember
    from app.models.transfer import Transfer
    from app.models.bank_config import BankConfig

# Many-to-many join table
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
    from_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), index=True, nullable=True
    )
    to_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), index=True, nullable=True
    )
    total_amount: Mapped[int] = mapped_column(Integer)
    transfer_count: Mapped[int] = mapped_column(Integer)
    paid_amount: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    status: Mapped[str] = mapped_column(String, default="pending", index=True)
    bank_config_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("bank_configs.id"), nullable=True
    )
    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )

    @property
    def remaining_amount(self) -> int:
        return self.total_amount - self.paid_amount

    # Relationships
    from_member: Mapped[TenantMember] = relationship(
        "TenantMember", foreign_keys=[from_member_id], lazy="selectin"
    )
    to_member: Mapped[TenantMember] = relationship(
        "TenantMember", foreign_keys=[to_member_id], lazy="selectin"
    )
    transfers: Mapped[list[Transfer]] = relationship(
        secondary=settlement_batch_transfers, lazy="selectin"
    )
    bank_config: Mapped[BankConfig | None] = relationship("BankConfig", lazy="selectin")
