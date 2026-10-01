from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.models.base import Base, BaseMixin
from app.utils.phone import to_e164


class User(Base, BaseMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_bin: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_account_number: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_account_name: Mapped[str | None] = mapped_column(String, nullable=True)
    webhook_secret: Mapped[str | None] = mapped_column(String, nullable=True)
    password_version: Mapped[int] = mapped_column(Integer, default=0)

    @validates("phone")
    def _normalize_phone(self, _key: str, value: str | None) -> str | None:
        # Persist phones in canonical E.164 form only. Unparseable input
        # collapses to NULL rather than store a half-baked raw value.
        return to_e164(value)
