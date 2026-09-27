"""UserSkillProfile — Postgres-backed per-user scalar preferences.

Replaces the legacy JSONB-blob profile (notes + lessons + counter entries) that
served the cortexmem A-Mem layer. After migrating to agno 3.x `learning=True`,
all episodic / semantic memory lives in agno's Learning tables. This table now
holds only the small set of domain-specific hot preferences the agent reads on
every turn — language, last-used bank config, auto-settle flag, QR compact mode,
and the close_expense accept/reject counters used to learn the flag.
"""
import uuid

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class UserSkillProfile(Base):
    """Per-user scalar preferences. PK = user_id (one row per authenticated user)."""

    __tablename__ = "user_skill_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    preferred_language: Mapped[str] = mapped_column(String(2), default="vi", nullable=False)
    last_used_bank_config_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    auto_settle_after_close: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_settle_samples: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    auto_settle_accepts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    qr_compact_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
