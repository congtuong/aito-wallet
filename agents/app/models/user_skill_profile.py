"""UserSkillProfile — Postgres-backed per-user learned profile.

One row per authenticated user. The profile is loaded once per agent run and
injected as a compact <400 token markdown block (Hermes USER.md analog).

Differs from CortexMem (vector memory):
  - Vector memory: long-tail episodic/semantic facts, embedding cost, similarity search.
  - This profile: small structured JSON, O(1) read, no embedding cost. Hot preferences.
"""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class UserSkillProfile(Base):
    """Per-user learned profile. PK = user_id (one profile per authenticated user).

    The profile JSONB payload matches the Pydantic UserSkillProfile schema in
    cortexmem.profile_store. We store it as JSONB so the schema can evolve
    without migrations (just new optional fields).
    """

    __tablename__ = "user_skill_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    # JSONB on postgres, JSON on sqlite (for tests). SQLAlchemy picks based on dialect.
    profile: Mapped[dict] = mapped_column(JSONB().with_variant(__import__("sqlalchemy").JSON(), "sqlite"), default=dict, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
