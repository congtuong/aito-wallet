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

from app.models.user_skill_profile import UserSkillProfile as UserSkillProfileRow
from cortexmem.profile_store import (
    CounterEntry,
    UserSkillProfile,
    _COUNTER_FIELDS,
    _empty_profile,
)


def _row_to_profile(row: UserSkillProfileRow) -> UserSkillProfile:
    """Reconstruct Pydantic profile from a DB row."""
    return UserSkillProfile.model_validate(row.profile)


def _profile_to_payload(profile: UserSkillProfile) -> dict[str, Any]:
    return profile.model_dump(mode="json")


class PostgresUserProfileStore:
    """Postgres-backed UserProfileStore. One row per user_id.

    UPSERT semantics on save — concurrent writes increment the version atomically.
    Read returns the latest committed version.
    """

    def __init__(self, session_maker) -> None:
        """session_maker: an async_sessionmaker bound to the agents service DB."""
        self._session_maker = session_maker

    async def get(self, user_id: str) -> UserSkillProfile:
        """Return the profile for the user, or a fresh empty profile if none exists."""
        user_uuid = uuid.UUID(user_id)  # raises if not UUID
        async with self._session_maker() as session:
            row = await session.get(UserSkillProfileRow, user_uuid)
            if row is None:
                return _empty_profile()
            return _row_to_profile(row)

    async def save(self, user_id: str, profile: UserSkillProfile) -> UserSkillProfile:
        """Full replace. Bumps version and updated_at, persists via UPSERT."""
        user_uuid = uuid.UUID(user_id)
        profile = profile.model_copy(deep=True)
        profile.version += 1
        profile.updated_at = datetime.now(timezone.utc)
        payload = _profile_to_payload(profile)

        async with self._session_maker() as session:
            stmt = pg_insert(UserSkillProfileRow).values(
                user_id=user_uuid,
                profile=payload,
                version=profile.version,
                updated_at=profile.updated_at,
            )
            # If a row already exists, overwrite the payload + bump version + touch updated_at.
            stmt = stmt.on_conflict_do_update(
                index_elements=[UserSkillProfileRow.user_id],
                set_={
                    "profile": stmt.excluded.profile,
                    "version": stmt.excluded.version,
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

    async def increment_counter(
        self,
        user_id: str,
        field: Literal["common_participants", "common_categories"],
        item_name: str,
        by: int = 1,
    ) -> UserSkillProfile:
        """Bump count for `item_name` in a counter list. Cap at top 20 by count desc."""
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
