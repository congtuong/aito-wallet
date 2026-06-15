"""Tests for FileUserProfileStore (file-backed per-user preference store)."""
import json
import uuid
from pathlib import Path

import pytest

from cortexmem.profile_store import (
    CounterEntry,
    FileUserProfileStore,
    UserSkillProfile,
)


@pytest.fixture
def store(tmp_path: Path) -> FileUserProfileStore:
    return FileUserProfileStore(tmp_path)


def _user_id() -> str:
    return str(uuid.uuid4())


# ── get ──────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_returns_empty_profile_when_no_file(store):
    profile = await store.get(_user_id())
    assert isinstance(profile, UserSkillProfile)
    assert profile.version == 1
    assert profile.preferred_language == "vi"
    assert profile.common_participants == []


@pytest.mark.asyncio
async def test_get_rejects_non_uuid_inputs(store):
    with pytest.raises(ValueError):
        await store.get("not-a-uuid")


# ── save + reload ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_save_bumps_version_and_writes_file(store, tmp_path):
    user_id = _user_id()

    profile = UserSkillProfile(preferred_language="en", default_paid_by_name="Alice")
    saved = await store.save(user_id, profile)
    assert saved.version == 2  # 1 → 2 on first save

    raw = (tmp_path / f"{user_id}.json").read_text()
    data = json.loads(raw)
    assert data["preferred_language"] == "en"
    assert data["default_paid_by_name"] == "Alice"
    assert data["version"] == 2


@pytest.mark.asyncio
async def test_corrupt_file_returns_empty(store, tmp_path):
    user_id = _user_id()
    target = tmp_path / f"{user_id}.json"
    target.write_text("not valid json {{{{")

    profile = await store.get(user_id)
    assert profile.version == 1
    assert profile.preferred_language == "vi"


# ── patch ────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_patch_merges_top_level_fields(store):
    user_id = _user_id()
    await store.save(user_id, UserSkillProfile(default_paid_by_name="Alice"))

    updated = await store.patch(user_id, {"default_paid_by_name": "Bob"})
    assert updated.default_paid_by_name == "Bob"
    assert updated.preferred_language == "vi"  # preserved


@pytest.mark.asyncio
async def test_patch_with_none_removes_field(store):
    user_id = _user_id()
    await store.save(user_id, UserSkillProfile(default_paid_by_name="Alice"))

    updated = await store.patch(user_id, {"default_paid_by_name": None})
    assert updated.default_paid_by_name is None


# ── increment_counter ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_increment_counter_inserts_and_sorts(store):
    user_id = _user_id()

    await store.increment_counter(user_id, "common_participants", "Bob")
    await store.increment_counter(user_id, "common_participants", "Alice")
    await store.increment_counter(user_id, "common_participants", "Bob", by=2)

    profile = await store.get(user_id)
    names_counts = [(p.name, p.count) for p in profile.common_participants]
    # Bob: 3, Alice: 1 — sorted desc by count.
    assert names_counts == [("Bob", 3), ("Alice", 1)]


@pytest.mark.asyncio
async def test_increment_counter_caps_at_20(store):
    user_id = _user_id()
    for i in range(30):
        await store.increment_counter(
            user_id, "common_categories", f"cat-{i:02d}", by=30 - i,
        )

    profile = await store.get(user_id)
    assert len(profile.common_categories) == 20
    # Top entry should be the one with the highest count (cat-00 → 30).
    assert profile.common_categories[0].name == "cat-00"


@pytest.mark.asyncio
async def test_increment_counter_rejects_unknown_field(store):
    with pytest.raises(ValueError, match="Unsupported counter field"):
        await store.increment_counter(_user_id(), "observed_patterns", "x")


# ── add_pattern ──────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_add_pattern_dedupes_and_caps(store):
    user_id = _user_id()

    await store.add_pattern(user_id, "Hay tao booking vao toi thứ 6")
    await store.add_pattern(user_id, "Hay tao booking vao toi thứ 6")  # dup
    await store.add_pattern(user_id, "Thường gộp batch trước khi trả")

    profile = await store.get(user_id)
    assert len(profile.observed_patterns) == 2
    # Newest first.
    assert profile.observed_patterns[0] == "Thường gộp batch trước khi trả"


# ── user isolation ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_user_isolation(store):
    user_a, user_b = _user_id(), _user_id()

    await store.save(user_a, UserSkillProfile(default_paid_by_name="Alice"))
    await store.save(user_b, UserSkillProfile(default_paid_by_name="Bob"))

    a = await store.get(user_a)
    b = await store.get(user_b)
    assert a.default_paid_by_name == "Alice"
    assert b.default_paid_by_name == "Bob"


# ── atomic write ─────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_no_temp_files_remain_after_save(store, tmp_path):
    user_id = _user_id()
    await store.save(user_id, UserSkillProfile(default_paid_by_name="Alice"))

    leftovers = [p for p in tmp_path.iterdir() if p.name.startswith(".")]
    assert leftovers == []


# ── compact prompt rendering ─────────────────────────────────────────────────


def test_to_compact_prompt_includes_known_fields():
    profile = UserSkillProfile(
        preferred_language="vi",
        default_paid_by_name="Alice",
        default_split_type="equal",
        common_participants=[CounterEntry(name="Bob", count=5)],
        common_categories=[CounterEntry(name="booking", count=3)],
        observed_patterns=["Hay tao expense vao toi"],
        auto_settle_after_close=True,
    )
    prompt = profile.to_compact_prompt()
    assert "## User Skill Profile" in prompt
    assert "Alice" in prompt
    assert "Bob (5)" in prompt
    assert "booking (3)" in prompt
    assert "proactively offer" in prompt


def test_to_compact_prompt_omits_empty_sections():
    prompt = UserSkillProfile().to_compact_prompt()
    assert "Default payer" not in prompt
    assert "Frequent" not in prompt
    assert "Common expense" not in prompt
