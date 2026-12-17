"""Minimal User model for accessing bank account info."""

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_mcp.models.base import Base, BaseMixin


class User(Base, BaseMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_bin: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_account_number: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_account_name: Mapped[str | None] = mapped_column(String, nullable=True)
    notify_telegram: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    notify_email: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
