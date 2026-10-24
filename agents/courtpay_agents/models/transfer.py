"""Transfer model — mirrors backend/app/models/transfer.py.

Read-only mirror used by manual `/`-commands to query debt/settlement data
without going through the LLM/MCP path. Schema must match exactly so SQLAlchemy
queries against the same `transfers` table work.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_agents.models.base import Base, BaseMixin


class Transfer(Base, BaseMixin):
    __tablename__ = "transfers"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    cash_out_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    from_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    to_member_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    amount: Mapped[int] = mapped_column(Integer)
    paid_amount: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant_members.id"))
    status: Mapped[str] = mapped_column(String, default="completed", index=True)

    @property
    def remaining_amount(self) -> int:
        return self.amount - self.paid_amount

    settlement_method: Mapped[str] = mapped_column(String, default="manual")
    source: Mapped[str] = mapped_column(String, default="manual")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    settled_by_webhook_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    split_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
