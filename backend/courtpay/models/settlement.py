from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Table, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship

from courtpay.models.base import Base, BaseMixin
from courtpay.models.bank_config import BankConfig
from courtpay.models.transfer import Transfer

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

    # ``total_amount`` holds what is *still* outstanding: the batch re-sums it
    # on every partial payment, so ``total_amount - paid_amount`` was never the
    # remainder. The routes derive the remainder from the linked transfers
    # (``_batch_remaining_amount``); nothing reads a property for it.

    # Relationships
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
    transfers: Mapped[list[Transfer]] = relationship(
        secondary=settlement_batch_transfers, lazy="selectin"
    )
    bank_config: Mapped[BankConfig | None] = relationship("BankConfig", lazy="selectin")
