"""BankConfig model — mirrors backend/app/models/bank_config.py.

Used by manual `/settle` to resolve bank details for VietQR generation.
"""
from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_agents.models.base import Base, BaseMixin


class BankConfig(Base, BaseMixin):
    __tablename__ = "bank_configs"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    bank_bin: Mapped[str] = mapped_column(String(10))
    bank_name: Mapped[str] = mapped_column(String(200))
    bank_short_name: Mapped[str] = mapped_column(String(50))
    bank_account_number: Mapped[str] = mapped_column(String(30))
    bank_account_name: Mapped[str] = mapped_column(String(200))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    label: Mapped[str | None] = mapped_column(String(100), nullable=True)
