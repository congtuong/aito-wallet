"""Tests for UserProfileStore.apply_decay across backends.

Lock behavior: both file and PG backends must anchor half-life decay to
`last_seen_at` (not `first_seen_at`), so recurring-touch notes don't decay
as if untouched since creation.

Also locks `VectorStore.list_recent` default impl returning [] (subclasses
override).
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from cortexmem.base import DecayProfile, VectorDocument, VectorStore
from cortexmem.profile_store import (
    FileUserProfileStore,
    MemoryNote,
    UserSkillProfile,
)


def _make_note(decay_profile: str, last_seen_offset_days: float, importance: float) -> MemoryNote:
    """Build a note with a controlled `last_seen_at` offset."""
    now = datetime.now(timezone.utc)
    note = MemoryNote(
        kind="failure",
        name=f"tool::{decay_profile}::{last_seen_offset_days}",
        decay_profile=decay_profile,
        importance=importance,
    )
    note.last_seen_at = now - timedelta(days=last_seen_offset_days)
    note.first_seen_at = now - timedelta(days=365)  # created long ago
    return note


@pytest.mark.asyncio
async def test_file_backend_apply_decay_anchors_to_last_seen_at(tmp_path: Path):
    """A note touched yesterday must NOT collapse after apply_decay, even
    if `first_seen_at` is a year ago."""
    store = FileUserProfileStore(tmp_path / "profiles.jsonl")
    user_id = "00000000-0000-0000-0000-000000000001"

    profile = UserSkillProfile()
    # 1-day-old touch → with last_seen_at anchor, episodic 7d half-life
    # gives score ≈ 0.5^(1/7) ≈ 0.907 → importance barely drops.
    # With first_seen_at anchor (1 year ago), score ≈ 0 → importance → 0.
    profile.notes.append(_make_note("episodic", last_seen_offset_days=1, importance=1.0))
    await store.save(user_id, profile)

    await store.apply_decay(user_id)
    result = await store.get(user_id)
    assert len(result.notes) == 1
    # importance must remain > 0.5 (last_seen_at anchor)
    assert result.notes[0].importance > 0.5, (
        f"decay anchored to wrong timestamp; importance={result.notes[0].importance}"
    )


@pytest.mark.asyncio
async def test_file_backend_apply_decay_skips_permanent_notes(tmp_path: Path):
    """permanent notes never decay."""
    store = FileUserProfileStore(tmp_path / "profiles.jsonl")
    user_id = "00000000-0000-0000-0000-000000000002"
    profile = UserSkillProfile()
    note = _make_note("permanent", last_seen_offset_days=365, importance=1.0)
    profile.notes.append(note)
    await store.save(user_id, profile)

    await store.apply_decay(user_id)
    result = await store.get(user_id)
    assert result.notes[0].importance == 1.0


@pytest.mark.asyncio
async def test_file_backend_apply_decay_handles_all_valid_profiles(tmp_path: Path):
    """All three documented profiles decay via DecayEngine without crashing."""
    store = FileUserProfileStore(tmp_path / "profiles.jsonl")
    user_id = "00000000-0000-0000-0000-000000000003"
    profile = UserSkillProfile()
    for profile_name in ("episodic", "semantic", "procedural"):
        profile.notes.append(_make_note(profile_name, last_seen_offset_days=2, importance=1.0))
    await store.save(user_id, profile)

    await store.apply_decay(user_id)
    result = await store.get(user_id)
    assert len(result.notes) == 3
    # All three notes must still be present and have importance > 0 (2-day
    # old touch → all half-lives >> 2 days → minor decay only).
    for note in result.notes:
        assert 0.0 < note.importance <= 1.0


class _StubVectorStore(VectorStore):
    """Minimal in-memory VectorStore for list_recent default test."""

    async def add_documents(self, docs, collection):
        pass

    async def search(self, query, collection, filter=None, k=3):
        return []

    async def ensure_collection(self, collection, vector_size):
        pass

    async def delete_collection(self, collection):
        pass

    async def delete_by_id(self, collection, doc_id):
        pass


@pytest.mark.asyncio
async def test_vector_store_list_recent_default_returns_empty():
    """VectorStore.list_recent default impl returns []. Subclasses override."""
    store = _StubVectorStore()
    docs = await store.list_recent(collection="anything", limit=10)
    assert docs == []
