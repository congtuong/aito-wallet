import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, DateTime
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.models.base import Base, BaseMixin
from app.utils.phone import to_e164


class TenantMember(Base, BaseMixin):
    __tablename__ = "tenant_members"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)
    balance: Mapped[int] = mapped_column(Integer, default=0)
    role: Mapped[str] = mapped_column(
        String, default="member"
    )  # owner, admin, member, guest
    joined_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now()
    )
    # Ghost-portal columns (migration 037). A member with
    # ``user_id IS NULL`` is a ghost — auth via ``pin_hash`` only.
    pin_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    pin_disabled_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )
    auth_version: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    # Phase 02: soft delete. ``archived_at`` flips from NULL to a
    # timestamp when a member is removed; rows are kept so historical
    # transfers / events still resolve. ``archived_reason`` carries an
    # optional machine-readable reason such as ``merged_into:{id}`` or
    # ``user_requested``.
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, index=True
    )
    archived_reason: Mapped[str | None] = mapped_column(String, nullable=True)

    @validates("phone")
    def _normalize_phone(self, _key: str, value: str | None) -> str | None:
        # Persist phones in canonical E.164 form only. Unparseable input
        # collapses to NULL rather than store a half-baked raw value.
        return to_e164(value)
