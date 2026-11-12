import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, validates

from courtpay.models.base import Base, BaseMixin, PhoneNormalizedMixin
from courtpay.utils.email import normalize_email


class TenantMember(PhoneNormalizedMixin, Base, BaseMixin):
    __tablename__ = "tenant_members"

    # The phone is the member's identifier: it is what they type at the
    # group's shared portal link, and it is what links a ghost row to the
    # account they create on first sign-in. It must therefore identify one
    # member inside a tenant — the same rule the service enforces, made
    # airtight at the database so a race cannot create two members a
    # reader cannot tell apart. Archived members are excluded: the service
    # guard only covers active ones too.
    #
    # Email is the alternate identifier: a ghost may be created with a
    # phone or an email (one is required). Both are matched on join. The
    # email index is case-insensitive because the model lower-cases it.
    __table_args__ = (
        Index(
            "uq_tenant_members_tenant_phone",
            "tenant_id",
            "phone",
            unique=True,
            postgresql_where=sa.text("archived_at IS NULL AND phone IS NOT NULL"),
            sqlite_where=sa.text("archived_at IS NULL AND phone IS NOT NULL"),
        ),
        Index(
            "uq_tenant_members_tenant_email",
            "tenant_id",
            "email",
            unique=True,
            postgresql_where=sa.text("archived_at IS NULL AND email IS NOT NULL"),
            sqlite_where=sa.text("archived_at IS NULL AND email IS NOT NULL"),
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)
    # Alternate identifier for phone-less ghosts. Stored canonical
    # (trimmed + lower-cased) by the validator below.
    email: Mapped[str | None] = mapped_column(String, nullable=True, index=True)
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
    pin_disabled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    auth_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Phase 02: soft delete. ``archived_at`` flips from NULL to a
    # timestamp when a member is removed; rows are kept so historical
    # transfers / events still resolve. ``archived_reason`` carries an
    # optional machine-readable reason such as ``merged_into:{id}`` or
    # ``user_requested``.
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    archived_reason: Mapped[str | None] = mapped_column(String, nullable=True)

    @property
    def has_pin(self) -> bool:
        """Whether a sign-in PIN is set on this row.

        The API exposes this flag instead of ``pin_hash``: a six-digit
        PIN's bcrypt hash is crackable offline, so it must never leave the
        server.
        """
        return self.pin_hash is not None

    @validates("email")
    def _normalize_email(self, _key: str, value: str | None) -> str | None:
        """Store emails in their canonical lookup form."""
        return normalize_email(value)
