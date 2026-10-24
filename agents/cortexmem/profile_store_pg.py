"""Postgres-backed UserProfileStore.

Production backend for multi-replica deployments. Same interface as
FileUserProfileStore; one row per authenticated user in `user_skill_profiles`.

The JSONB payload matches UserSkillProfile Pydantic schema, so the schema can
evolve without migrations (new optional fields just appear in the JSONB).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from cortexmem.profile_store import (
    CounterEntry,
    MemoryNote,
    UserSkillProfile,
    _COUNTER_FIELDS,
    _empty_profile,
    normalize_note_name,
)


def _row_to_profile(row: Any) -> UserSkillProfile:
    """Reconstruct Pydantic profile from a DB row."""
    return UserSkillProfile.model_validate(row.profile)


def _profile_to_payload(profile: UserSkillProfile) -> dict[str, Any]:
    return profile.model_dump(mode="json")


class PostgresUserProfileStore:
    """Postgres-backed UserProfileStore. One row per user_id.

    UPSERT semantics on save — concurrent writes increment the version atomically.
    Read returns the latest committed version.
    """

    def __init__(self, session_maker, row_class: Any = None) -> None:
        """session_maker: an async_sessionmaker bound to the agents service DB.

        row_class: the ORM row this store persists. It is passed in rather
        than imported so this package stays independent of the service that
        owns the database — the caller knows which table it means.
        """
        self._session_maker = session_maker
        self._row_class = row_class

    async def get(self, user_id: str) -> UserSkillProfile:
        """Return the profile for the user, or a fresh empty profile if none exists."""
        user_uuid = uuid.UUID(user_id)  # raises if not UUID
        async with self._session_maker() as session:
            row = await session.get(self._row_class, user_uuid)
            if row is None:
                return _empty_profile()
            profile = _row_to_profile(row)
            profile._rebuild_index()
            return profile

    async def save(self, user_id: str, profile: UserSkillProfile) -> UserSkillProfile:
        """Full replace. Bumps version and updated_at, persists via UPSERT."""
        user_uuid = uuid.UUID(user_id)
        profile = profile.model_copy(deep=True)
        profile.version += 1
        # The column is a naive timestamp (no timezone), so the value has
        # to be naive UTC — an aware datetime is rejected by the driver.
        profile.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        profile._rebuild_index()
        payload = _profile_to_payload(profile)

        async with self._session_maker() as session:
            # The column is ``profile_version`` (the Pydantic model calls
            # it ``version``); writing ``version`` raised
            # "AttributeError('version')" and the profile was never saved.
            stmt = pg_insert(self._row_class).values(
                user_id=user_uuid,
                profile=payload,
                profile_version=profile.version,
                updated_at=profile.updated_at,
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=[self._row_class.user_id],
                set_={
                    "profile": stmt.excluded.profile,
                    "profile_version": stmt.excluded.profile_version,
                    "updated_at": stmt.excluded.updated_at,
                },
            )
            await session.execute(stmt)
            await session.commit()
        return profile

    async def patch(
        self,
        user_id: str,
        updates: dict[str, Any],
    ) -> UserSkillProfile:
        """Merge top-level fields. Lists/Counters are NOT deep-merged."""
        current = await self.get(user_id)
        data = current.model_dump()
        for key, value in updates.items():
            if value is None:
                data.pop(key, None)
            else:
                data[key] = value
        updated = UserSkillProfile.model_validate(data)
        return await self.save(user_id, updated)

    # ---- note graph ops (delegates to in-memory; persistence via save) ----

    async def upsert_note(self, user_id: str, note: MemoryNote) -> UserSkillProfile:
        """Insert or evolve a note. See FileUserProfileStore.upsert_note for full logic."""
        profile = await self.get(user_id)
        note.name = normalize_note_name(note.name)
        if note.embedding_hint is None:
            note.embedding_hint = note.content or note.name
        if note.valid_from is None:
            note.valid_from = datetime.now(timezone.utc)

        key = f"{note.kind}::{note.name}"
        existing_id = profile.note_index.get(key)
        if existing_id:
            existing = next(
                (n for n in profile.notes if n.id == existing_id and n.is_active()),
                None,
            )
            if existing is not None:
                if note.content and note.content != existing.content:
                    existing.valid_to = datetime.now(timezone.utc)
                    existing.importance = max(0.0, existing.importance * 0.5)
                    profile.notes.append(note)
                else:
                    existing.last_seen_at = note.last_seen_at
                    existing.importance = min(1.0, existing.importance + 0.05)
                return await self.save(user_id, profile)

        profile.notes.append(note)
        return await self.save(user_id, profile)

    async def get_note(self, user_id: str, kind: str, name: str) -> MemoryNote | None:
        profile = await self.get(user_id)
        return profile.get_note(kind, normalize_note_name(name))

    async def list_notes(self, user_id: str, kind: str | None = None) -> list[MemoryNote]:
        profile = await self.get(user_id)
        return profile.active_notes(kind)

    async def soft_delete_note(self, user_id: str, note_id: str) -> UserSkillProfile:
        profile = await self.get(user_id)
        for n in profile.notes:
            if n.id == note_id and n.is_active():
                n.valid_to = datetime.now(timezone.utc)
                n.importance = 0.0
                break
        return await self.save(user_id, profile)

    # ---- maintenance ----

    async def consolidate(self, user_id: str) -> UserSkillProfile:
        """No-op stub. Real consolidation in note_evolution.consolidate_profile_via_llm.

        Cron jobs call that directly with the store reference.
        """
        return await self.get(user_id)

    async def apply_decay(self, user_id: str) -> UserSkillProfile:
        """Multiply importance of all active notes by half-life decay factor."""
        from cortexmem.decay import DecayEngine

        profile = await self.get(user_id)
        now = datetime.now(timezone.utc)
        # Map string decay_profile → DecayProfile enum. Unknown values are
        # skipped (matches file-backend behaviour where half_life_map.get
        # falls back to a no-op).
        profile_map: dict[str, DecayProfile] = {
            "episodic": DecayProfile.EPISODIC,
            "semantic": DecayProfile.SEMANTIC,
            "procedural": DecayProfile.PROCEDURAL,
        }
        for n in profile.notes:
            if not n.is_active() or n.decay_profile == "permanent":
                continue
            profile_enum = profile_map.get(n.decay_profile or "")
            if profile_enum is None:
                continue
            # Anchor decay to last_seen_at (matches file backend in
            # profile_store.py). Using first_seen_at made recurring-touch
            # notes decay as if untouched since creation.
            score = DecayEngine.compute_decay_score(
                created_at=n.last_seen_at,
                profile=profile_enum,
                reference_time=now,
            )
            n.importance = max(0.0, n.importance * score)
        profile.last_decay_at = now
        return await self.save(user_id, profile)

    # ---- lessons ----

    async def add_lesson(
        self, user_id: str, lesson: str, max_lessons: int = 15
    ) -> UserSkillProfile:
        profile = await self.get(user_id)
        lesson = (lesson or "").strip()
        if not lesson or lesson in profile.learned_lessons:
            return profile
        profile.learned_lessons = [lesson, *profile.learned_lessons][:max_lessons]
        return await self.save(user_id, profile)

    async def remove_lesson(self, user_id: str, lesson: str) -> UserSkillProfile:
        profile = await self.get(user_id)
        profile.learned_lessons = [l for l in profile.learned_lessons if l != lesson]
        return await self.save(user_id, profile)

    # ---- legacy (kept for backward compat) ----

    async def increment_counter(
        self,
        user_id: str,
        field: Literal["common_participants", "common_payers", "common_categories"],
        item_name: str,
        by: int = 1,
    ) -> UserSkillProfile:
        """Bump count for `item_name` in a counter list. Cap at top 20 by count desc."""
        if field not in _COUNTER_FIELDS:
            raise ValueError(f"Unsupported counter field: {field}")
        profile = await self.get(user_id)
        counters: list[CounterEntry] = list(getattr(profile, field))
        existing = next((c for c in counters if c.name == item_name), None)
        now = datetime.now(timezone.utc)
        if existing:
            existing.count += by
            existing.last_seen_at = now
        else:
            counters.append(CounterEntry(name=item_name, count=by, last_seen_at=now))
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


# Imported lazily inside apply_decay to avoid circular import at module load
from cortexmem.base import DecayProfile  # noqa: E402
