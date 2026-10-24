import uuid
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, validates

from courtpay.utils.phone import to_e164


class Base(DeclarativeBase):
    pass


class BaseMixin:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class PhoneNormalizedMixin:
    """Stores the ``phone`` column in canonical E.164 form.

    Mixed into every model that carries a phone number so the
    normalization rule is written once (``courtpay.utils.phone`` owns
    the parsing itself).
    """

    @validates("phone")
    def _normalize_phone(self, _key: str, value: str | None) -> str | None:
        # Persist phones in canonical E.164 form only. Unparseable input
        # collapses to NULL rather than store a half-baked raw value.
        return to_e164(value)
