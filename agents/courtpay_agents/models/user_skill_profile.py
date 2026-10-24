"""UserSkillProfile — Postgres-backed per-user preferences + cortexmem A-Mem blob.

Holds two layers side by side, written by independent stores:

  1. **Typed scalar columns** — read/written by `app/agent/preferences/store.py`
     and exposed via `routers/preferences.py`. Hot preferences the agent reads
     every turn (language, last-used bank config, auto-settle flag, QR mode,
     close_expense accept/reject counters).

  2. **`profile` JSONB blob** — read/written by
     `cortexmem/profile_store_pg.py:PostgresUserProfileStore`. Full A-Mem
     graph (notes, lessons, learned_lessons, note_index, last_decay_at, etc.)
     matching the Pydantic schema in `cortexmem/profile_store.UserSkillProfile`.

The two layers coexist: the API exposes the scalars; the cortexmem memory
subsystem owns the linked-note graph. They never compete for the same key.

Cortexmem episodic/semantic memory also lives in agno's Learning subsystem
(Agent(learning=True)) — both layers are present on purpose (the agno stores
hold free-form facts; cortexmem holds typed structured memory).
"""
import json
import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, TypeDecorator, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_agents.models.base import Base


class _JsonSerializedDict(TypeDecorator):
    """JSON column that always binds as serialized TEXT.

    SA's `JSON` type relies on the sqlite JSON1 extension for dict binding.
    When aiosqlite binds via plain sqlite3 binary protocol, raw `dict` is
    rejected with `type 'dict' is not supported`. We coerce to TEXT up front
    so both PG (JSONB) and sqlite (TEXT) bind cleanly without an extension.
    """

    impl = JSON
    cache_ok = True

    def process_bind_param(self, value, dialect):  # type: ignore[override]
        if value is None:
            return None
        return json.dumps(value, ensure_ascii=False, default=str)

    def process_result_value(self, value, dialect):  # type: ignore[override]
        if value is None:
            return {}
        if isinstance(value, (dict, list)):
            return value
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return {}


class UserSkillProfile(Base):
    """Per-user preferences + cortexmem A-Mem blob. PK = user_id."""

    __tablename__ = "user_skill_profiles"

    # --- typed scalar columns (preferences API) ---
    user_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    preferred_language: Mapped[str] = mapped_column(String(2), default="vi", nullable=False)
    last_used_bank_config_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    auto_settle_after_close: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_settle_samples: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    auto_settle_accepts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    qr_compact_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # --- cortexmem A-Mem blob (matches cortexmem.profile_store.UserSkillProfile) ---
    # JSONB on postgres, JSON-as-TEXT on sqlite (tests). The TypeDecorator
    # always serializes via json.dumps so aiosqlite's plain sqlite3 binary
    # binding path doesn't reject `dict`.
    profile: Mapped[dict] = mapped_column(
        _JsonSerializedDict().with_variant(JSONB(), "postgresql"),
        default=dict,
        server_default=text("'{}'"),
        nullable=False,
    )
    profile_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
