"""UserSkillProfile — per-user preference store (Hermes USER.md analog).

Distinct from CortexMem vector memory:
  - Vector memory: long-tail episodic/semantic facts, queried by similarity, costs embeddings.
  - Profile: small structured JSON, O(1) read, no embedding cost. Hot preferences and counters.

The agent reads the profile at session start to apply learned defaults
(language, default payer, common participants, common categories) and writes
back after successful actions to grow the profile incrementally via counters.

Storage: file-based JSON at {base_path}/{user_id}.json (test/dev).
For production, use PostgresUserProfileStore in profile_store_pg.py.

Key is user_id (authenticated user), not member_id. A member must register as
a user to use the agent — the profile tracks the user's habits across sessions.
"""
from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field


class CounterEntry(BaseModel):
    """A name → frequency counter, sorted descending by caller."""
    name: str
    count: int = 1


class UserSkillProfile(BaseModel):
    """Compact learned profile for a single authenticated user.

    Mutate via patch / increment_counter; avoid direct field assignment.
    """

    # Language the user prefers to chat in.
    preferred_language: Literal["vi", "en"] = "vi"
    # The member who usually pays for shared expenses (most common paid_by).
    default_paid_by_name: str | None = None
    # Default split strategy the user reaches for.
    default_split_type: Literal["equal", "custom", "percentage"] | None = None
    # Members this user frequently groups with. Sorted by count desc by helper.
    common_participants: list[CounterEntry] = Field(default_factory=list)
    # Cash-out categories the user records. Sorted by count desc by helper.
    common_categories: list[CounterEntry] = Field(default_factory=list)
    # Free-form observed patterns written by the LLM during reflection.
    # Examples: "Thường tạo booking sân vào tối thứ 6", "Hay gộp batch trước khi trả".
    observed_patterns: list[str] = Field(default_factory=list)
    # Last bank config UUID the user successfully used (for default QR generation).
    last_used_bank_config_id: uuid.UUID | None = None
    # If true, after a successful close_expense the agent should proactively
    # offer to generate a settlement QR.
    auto_settle_after_close: bool = True
    # Compact QR layout (smaller) vs full layout (with bank name, account).
    qr_compact_mode: bool = False

    # Bookkeeping.
    version: int = 1
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_compact_prompt(self) -> str:
        """Render the profile as a short markdown block for system prompt injection.

        Goal: <400 tokens. Agent reads this once at session start, not per turn.
        """
        lines: list[str] = ["## User Skill Profile (learned)"]
        lines.append(f"- Language: {self.preferred_language}")
        if self.default_paid_by_name:
            lines.append(f"- Default payer: {self.default_paid_by_name}")
        if self.default_split_type:
            lines.append(f"- Default split: {self.default_split_type}")
        if self.common_participants:
            top = ", ".join(f"{p.name} ({p.count})" for p in self.common_participants[:5])
            lines.append(f"- Frequent co-players: {top}")
        if self.common_categories:
            top = ", ".join(f"{c.name} ({c.count})" for c in self.common_categories[:5])
            lines.append(f"- Common expense categories: {top}")
        if self.observed_patterns:
            lines.append("- Observed patterns:")
            for p in self.observed_patterns[:3]:
                lines.append(f"  - {p}")
        if self.auto_settle_after_close:
            lines.append("- After close_expense, proactively offer to generate settlement QR.")
        return "\n".join(lines)


class UserProfileStore(Protocol):
    """Backend-agnostic profile store. Implementations: file (test) and postgres (prod).

    All methods are async because the postgres backend needs async I/O.
    """

    async def get(self, user_id: str) -> UserSkillProfile: ...
    async def save(self, user_id: str, profile: UserSkillProfile) -> UserSkillProfile: ...
    async def patch(self, user_id: str, updates: dict[str, Any]) -> UserSkillProfile: ...
    async def increment_counter(
        self,
        user_id: str,
        field: Literal["common_participants", "common_categories"],
        item_name: str,
        by: int = 1,
    ) -> UserSkillProfile: ...
    async def add_pattern(
        self, user_id: str, pattern: str, max_patterns: int = 10
    ) -> UserSkillProfile: ...


def _empty_profile() -> UserSkillProfile:
    return UserSkillProfile()


# Counter fields that may be patched/incremented.
_COUNTER_FIELDS = ("common_participants", "common_categories")


class FileUserProfileStore:
    """File-backed profile store keyed by user_id.

    Used for tests and single-replica dev. Production should use
    PostgresUserProfileStore (profile_store_pg.py) for multi-replica safety.
    """

    def __init__(self, base_path: str | Path) -> None:
        self._base = Path(base_path)

    def _path_for(self, user_id: str) -> Path:
        # user_id is the only key now. Validate UUID to prevent path injection.
        uuid.UUID(user_id)  # raises if not UUID
        return self._base / f"{user_id}.json"

    async def get(self, user_id: str) -> UserSkillProfile:
        """Return the profile for the user, or a fresh empty profile if none exists."""
        path = self._path_for(user_id)
        if not path.exists():
            return _empty_profile()
        raw = path.read_text(encoding="utf-8")
        try:
            data = json.loads(raw)
            return UserSkillProfile.model_validate(data)
        except (json.JSONDecodeError, ValueError):
            # Corrupt file — return empty rather than crash. Next write overwrites.
            return _empty_profile()

    async def save(self, user_id: str, profile: UserSkillProfile) -> UserSkillProfile:
        """Full replace. Bumps version and updated_at."""
        profile = profile.model_copy(deep=True)
        profile.version += 1
        profile.updated_at = datetime.now(timezone.utc)
        await self._write_atomic(user_id, profile.model_dump(mode="json"))
        return profile

    async def patch(
        self,
        user_id: str,
        updates: dict[str, Any],
    ) -> UserSkillProfile:
        """Merge top-level fields. Lists/Counters are NOT deep-merged — caller must
        fetch, edit, and call save() if they need list mutations.
        """
        current = await self.get(user_id)
        data = current.model_dump()
        for key, value in updates.items():
            if value is None:
                data.pop(key, None)
            else:
                data[key] = value
        updated = UserSkillProfile.model_validate(data)
        return await self.save(user_id, updated)

    async def increment_counter(
        self,
        user_id: str,
        field: Literal["common_participants", "common_categories"],
        item_name: str,
        by: int = 1,
    ) -> UserSkillProfile:
        """Bump count for `item_name` in a counter list. Inserts at head if new.

        Sorts the list by count desc and caps to top 20 to keep file small.
        """
        if field not in _COUNTER_FIELDS:
            raise ValueError(f"Unsupported counter field: {field}")
        profile = await self.get(user_id)
        counters: list[CounterEntry] = list(getattr(profile, field))
        existing = next((c for c in counters if c.name == item_name), None)
        if existing:
            existing.count += by
        else:
            counters.append(CounterEntry(name=item_name, count=by))
        counters.sort(key=lambda c: -c.count)
        setattr(profile, field, counters[:20])
        return await self.save(user_id, profile)

    async def add_pattern(
        self,
        user_id: str,
        pattern: str,
        max_patterns: int = 10,
    ) -> UserSkillProfile:
        """Append a freeform pattern if it's not a duplicate. Cap to max_patterns."""
        profile = await self.get(user_id)
        if pattern and pattern not in profile.observed_patterns:
            patterns = [pattern, *profile.observed_patterns]
            profile.observed_patterns = patterns[:max_patterns]
            return await self.save(user_id, profile)
        return profile

    async def _write_atomic(
        self, user_id: str, payload: dict[str, Any]
    ) -> None:
        path = self._path_for(user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Write to temp file in the same dir, then os.replace for atomicity.
        fd, tmp_path = tempfile.mkstemp(
            dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, path)
        except Exception:
            # Best-effort cleanup if rename failed.
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise
