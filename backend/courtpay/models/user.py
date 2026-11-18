from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, validates

from courtpay.models.base import Base, BaseMixin, PhoneNormalizedMixin
from courtpay.utils.email import normalize_email


class User(PhoneNormalizedMixin, Base, BaseMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String, unique=True, index=True)
    # Nullable for OAuth users (no password). Phase 01 migration.
    password_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    name: Mapped[str] = mapped_column(String)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_bin: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_account_number: Mapped[str | None] = mapped_column(String, nullable=True)
    bank_account_name: Mapped[str | None] = mapped_column(String, nullable=True)
    # The recipient's own MoMo receive link (https://nhantien.momo.vn/…).
    # Personal, not tenant-wide: it routes money to the creditor's wallet, so
    # it lives with the other personal payout fields and is never used as a
    # tenant default.
    momo_link: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # The payer's own banking app (a VietQR app id such as ``mb``), used to
    # preselect the launcher in the payment dialog so paying one's own debt
    # is one tap instead of a picker every time.
    preferred_bank_app: Mapped[str | None] = mapped_column(String(20), nullable=True)
    webhook_secret: Mapped[str | None] = mapped_column(String, nullable=True)
    password_version: Mapped[int] = mapped_column(Integer, default=0)

    # Channel preferences. In-app is the primary surface and has no column:
    # it is always delivered. Telegram/email are optional and default on so
    # existing members keep the behaviour they had before this field existed.
    notify_telegram: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    notify_email: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    # Email verification — Phase 01.
    @validates("email")
    def _canonical_email(self, _key: str, value: str) -> str:
        """Store the trimmed, lower-cased form so the row is one identity."""
        return normalize_email(value) or value

    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    email_verification_code_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    email_verification_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # OAuth prep — Phase 01. ``provider_subject`` is the provider-issued
    # stable id; NULL for password rows.
    auth_provider: Mapped[str] = mapped_column(String(20), default="password")
    provider_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "auth_provider", "provider_subject", name="uq_users_auth_provider_subject"
        ),
    )
