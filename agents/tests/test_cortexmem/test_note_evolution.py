"""Tests for A-Mem note evolution orchestrator (cortexmem/note_evolution.py)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest

from cortexmem.note_evolution import (
    _cosine,
    _find_links,
    _hash_embed,
    cluster_trajectories,
    consolidate_profile_via_llm,
    upsert_note,
)
from cortexmem.profile_store import (
    FileUserProfileStore,
    MemoryNote,
    UserSkillProfile,
)


# ── hash embed + cosine ──────────────────────────────────────────────────────


def test_hash_embed_is_deterministic():
    a = _hash_embed("hello world")
    b = _hash_embed("hello world")
    assert a == b
    assert len(a) == 64


def test_hash_embed_differs_for_different_text():
    a = _hash_embed("hello world")
    b = _hash_embed("goodbye world")
    assert a != b


def test_cosine_returns_zero_for_mismatched_lengths():
    assert _cosine([1.0, 0.0], [1.0, 0.0, 0.0]) == 0.0


def test_cosine_returns_zero_for_empty():
    assert _cosine([], [1.0]) == 0.0


def test_cosine_high_for_identical_normalized_vectors():
    v = _hash_embed("alpha beta gamma")
    assert _cosine(v, v) > 0.99


# ── find_links ───────────────────────────────────────────────────────────────


def test_find_links_returns_above_threshold():
    n1 = MemoryNote(kind="person", name="alice", embedding_hint="alice often pays for booking")
    n2 = MemoryNote(kind="person", name="bob", embedding_hint="alice often pays for booking")  # same text
    n3 = MemoryNote(kind="category", name="booking", embedding_hint="xyzzy unrelated")
    new_emb = _hash_embed("alice often pays for booking")
    links = _find_links(new_emb, [n1, n2, n3], threshold=0.5, fallback_threshold=0.5)
    # n1 and n2 should both link (same text)
    assert len(links) >= 1


def test_find_links_skips_inactive_and_unembedded():
    n1 = MemoryNote(kind="person", name="alice", embedding_hint="x", valid_to=datetime.now(timezone.utc))
    n2 = MemoryNote(kind="person", name="bob", embedding_hint=None)
    new_emb = _hash_embed("x")
    links = _find_links(new_emb, [n1, n2], threshold=0.0)
    assert links == []


def test_find_links_respects_top_k():
    notes = [
        MemoryNote(kind="person", name=f"p{i}", embedding_hint=f"shared text {i % 3}")
        for i in range(10)
    ]
    new_emb = _hash_embed("shared text 1")
    links = _find_links(new_emb, notes, top_k=3, threshold=0.5, fallback_threshold=0.5)
    assert len(links) <= 3


# ── upsert_note: full pipeline ───────────────────────────────────────────────


@pytest.fixture
def store(tmp_path: Path) -> FileUserProfileStore:
    return FileUserProfileStore(tmp_path)


@pytest.fixture
def user_id() -> str:
    return str(uuid.uuid4())


@pytest.mark.asyncio
async def test_upsert_note_creates_new_note(store, user_id):
    profile = await store.get(user_id)
    note = MemoryNote(kind="person", name="alice", content="Often pays for booking")
    out = await upsert_note(profile, note, store=store, user_id=user_id)
    assert any(n.name == "alice" for n in out.active_notes("person"))


@pytest.mark.asyncio
async def test_upsert_note_dedupes_by_kind_name(store, user_id):
    profile = await store.get(user_id)
    n1 = MemoryNote(kind="person", name="alice", content="Often pays for booking")
    await upsert_note(profile, n1, store=store, user_id=user_id)
    profile2 = await store.get(user_id)
    n2 = MemoryNote(kind="person", name="alice", content="Often pays for booking")
    out = await upsert_note(profile2, n2, store=store, user_id=user_id)
    # Should still be one active note (touched, not duplicated)
    active_alice = [n for n in out.active_notes("person") if n.name == "alice"]
    assert len(active_alice) == 1


@pytest.mark.asyncio
async def test_upsert_note_soft_conflict_on_content_change(store, user_id):
    profile = await store.get(user_id)
    n1 = MemoryNote(kind="person", name="alice", content="Often pays for booking")
    await upsert_note(profile, n1, store=store, user_id=user_id)
    profile2 = await store.get(user_id)
    n2 = MemoryNote(kind="person", name="alice", content="Pays for shuttlecock")
    out = await upsert_note(profile2, n2, store=store, user_id=user_id)
    # Old should be soft-closed; new active appended
    alice_notes = [n for n in out.notes if n.name == "alice"]
    active = [n for n in alice_notes if n.is_active()]
    closed = [n for n in alice_notes if not n.is_active()]
    assert len(active) == 1
    assert active[0].content == "Pays for shuttlecock"
    assert len(closed) >= 1


@pytest.mark.asyncio
async def test_upsert_note_finds_links_via_cosine(store, user_id):
    profile = await store.get(user_id)
    seed = MemoryNote(
        kind="person", name="alice",
        content="Often pays for booking",
        embedding_hint="alice pays for booking fees",
    )
    await upsert_note(profile, seed, store=store, user_id=user_id)
    new = MemoryNote(
        kind="person", name="bob",  # distinct name so merge skips; cosine link still forms
        content="Pays for booking",
        embedding_hint="alice pays for booking fees",  # identical hint = cosine link
    )
    out = await upsert_note(profile, new, store=store, user_id=user_id)
    new_note = next(n for n in out.active_notes("person") if n.name == "bob")
    # Should link to alice via identical embedding
    assert seed.id in new_note.links


@pytest.mark.asyncio
async def test_upsert_note_with_llm_extractor_mutates_attrs(store, user_id):
    class FakeExtractor:
        async def generate_note_attrs(self, *, kind, name, raw_content, linked_context):
            return {
                "content": f"LLM-generated: {name}",
                "keywords": [name, "kw"],
                "tags": ["tag"],
                "importance": 0.7,
            }

    profile = await store.get(user_id)
    note = MemoryNote(kind="person", name="alice", content="initial")
    out = await upsert_note(profile, note, store=store, user_id=user_id, llm_extractor=FakeExtractor())
    saved = next(n for n in out.active_notes("person") if n.name == "alice")
    assert saved.content == "LLM-generated: alice"
    assert saved.importance == 0.7
    assert "alice" in saved.keywords


@pytest.mark.asyncio
async def test_upsert_note_handles_llm_failure(store, user_id):
    class BrokenExtractor:
        async def generate_note_attrs(self, **_):
            raise RuntimeError("LLM down")

    profile = await store.get(user_id)
    note = MemoryNote(kind="person", name="alice", content="initial")
    out = await upsert_note(profile, note, store=store, user_id=user_id, llm_extractor=BrokenExtractor())
    # Should keep initial attrs
    saved = next(n for n in out.active_notes("person") if n.name == "alice")
    assert saved.content == "initial"


# ── consolidate_profile_via_llm ──────────────────────────────────────────────


@pytest.mark.asyncio
async def test_consolidate_no_op_without_llm(store, user_id):
    profile = UserSkillProfile(
        notes=[MemoryNote(kind="person", name="alice", content="x")]
    )
    out = await consolidate_profile_via_llm(profile, store=store, user_id=user_id)
    assert len(out.active_notes()) == 1


@pytest.mark.asyncio
async def test_consolidate_drops_and_merges(store, user_id):
    class FakeConsolidator:
        async def consolidate_notes(self, notes):
            return {
                "keep_ids": [notes[0]["id"]],
                "merged": [
                    {"kind": "person", "name": "alice_summary", "content": "summary", "importance": 0.8}
                ],
                "dropped_reasons": [],
            }

    profile = UserSkillProfile(
        notes=[
            MemoryNote(kind="person", name="alice1", content="x"),
            MemoryNote(kind="person", name="alice2", content="y"),
        ]
    )
    out = await consolidate_profile_via_llm(profile, llm_extractor=FakeConsolidator(), store=store, user_id=user_id)
    active_names = {n.name for n in out.active_notes("person")}
    assert "alice_summary" in active_names


@pytest.mark.asyncio
async def test_consolidate_handles_llm_failure(store, user_id):
    class Broken:
        async def consolidate_notes(self, _):
            raise RuntimeError("down")

    profile = UserSkillProfile(notes=[MemoryNote(kind="person", name="alice", content="x")])
    out = await consolidate_profile_via_llm(profile, llm_extractor=Broken(), store=store, user_id=user_id)
    assert len(out.notes) == 1  # unchanged


# ── cluster_trajectories ─────────────────────────────────────────────────────


def test_cluster_trajectories_below_min_cluster_returns_zero():
    profile = UserSkillProfile(notes=[
        MemoryNote(kind="pattern", name=f"p{i}", content="x", embedding_hint=f"x{i}")
        for i in range(2)
    ])
    assert cluster_trajectories(profile) == 0


def test_cluster_trajectories_merges_similar():
    hint = "shared trajectory hint alpha"
    notes = [
        MemoryNote(kind="pattern", name=f"traj::{i}", content="intent x", embedding_hint=hint, success_count=2)
        for i in range(4)
    ]
    profile = UserSkillProfile(notes=notes)
    merges = cluster_trajectories(profile, similarity_threshold=0.7, min_cluster=3)
    assert merges >= 2
    # The remaining active note should have summed success_count
    active = profile.active_notes("pattern")
    assert sum(n.success_count for n in active) >= 8


# ── MemoryNote defaults ──────────────────────────────────────────────────────


def test_memory_note_is_active_by_default():
    n = MemoryNote(kind="person", name="x")
    assert n.is_active() is True


def test_memory_note_valid_to_makes_inactive():
    n = MemoryNote(kind="person", name="x", valid_to=datetime.now(timezone.utc))
    assert n.is_active() is False


def test_normalize_lowercases_and_trims():
    from cortexmem.profile_store import normalize_note_name
    assert normalize_note_name("  Alice BOB  ") == "alice bob"


# ── semantic merge (hot-path clustering) ─────────────────────────────────────


@pytest.mark.asyncio
async def test_upsert_note_merges_near_duplicate_name_and_text(store, user_id):
    """Two writes with same kind+name+very-similar text → merge (no new note)."""
    n1 = MemoryNote(
        kind="person", name="alice",
        content="Often pays for booking",
        embedding_hint="person alice often pays for booking fees",
    )
    profile = await upsert_note(await store.get(user_id), n1, store=store, user_id=user_id)
    assert len(profile.active_notes("person")) == 1

    n2 = MemoryNote(
        kind="person", name="alice",  # same name
        content="Often pays for booking",
        embedding_hint="person alice often pays for booking fees",  # same hint
    )
    profile = await upsert_note(await store.get(user_id), n2, store=store, user_id=user_id)
    # Should still be 1 active (touched, not duplicated)
    assert len(profile.active_notes("person")) == 1
    # Importance should have bumped
    assert profile.active_notes("person")[0].importance >= n1.importance


@pytest.mark.asyncio
async def test_upsert_note_does_NOT_merge_different_people(store, user_id):
    """alice vs bob with similar templated hint → 2 distinct notes (name gate)."""
    n1 = MemoryNote(
        kind="person", name="alice",
        embedding_hint="payer alice category booking",
    )
    await upsert_note(await store.get(user_id), n1, store=store, user_id=user_id)

    n2 = MemoryNote(
        kind="person", name="bob",
        embedding_hint="payer bob category booking",  # very similar text but different name
    )
    profile = await upsert_note(await store.get(user_id), n2, store=store, user_id=user_id)
    names = {n.name for n in profile.active_notes("person")}
    assert names == {"alice", "bob"}


@pytest.mark.asyncio
async def test_upsert_note_merges_typo_name(store, user_id):
    """alice vs aliec (typo) with similar text → merge."""
    n1 = MemoryNote(
        kind="person", name="alice",
        content="Often pays for booking",
    )
    await upsert_note(await store.get(user_id), n1, store=store, user_id=user_id)

    n2 = MemoryNote(
        kind="person", name="aliec",  # typo
        content="Often pays for booking",
    )
    profile = await upsert_note(await store.get(user_id), n2, store=store, user_id=user_id)
    # Should merge into alice (the earlier one)
    names = {n.name for n in profile.active_notes("person")}
    assert names == {"alice"}


@pytest.mark.asyncio
async def test_upsert_note_does_NOT_merge_failures(store, user_id):
    """Failure notes are NOT mergeable — each error is a distinct signal."""
    for i in range(3):
        n = MemoryNote(
            kind="failure", name=f"create_expense::validation error {i}",
            content=f"validation error {i}",
            error_class="validation",
            error_signature=f"validation error {i}",
        )
        await upsert_note(await store.get(user_id), n, store=store, user_id=user_id)
    profile = await store.get(user_id)
    fails = profile.active_notes("failure")
    # All 3 should be preserved (failure kind excluded from merge)
    assert len(fails) == 3


@pytest.mark.asyncio
async def test_upsert_note_merge_bumps_success_count_for_pattern(store, user_id):
    """Pattern notes accumulate success_count on merge (cluster effect)."""
    n1 = MemoryNote(
        kind="pattern", name="trajectory::book and close",
        content="intent: book a court and close it",
        embedding_hint="trajectory: book a court and close it",
        success_count=1,
    )
    await upsert_note(await store.get(user_id), n1, store=store, user_id=user_id)

    # Second hit with near-identical text
    n2 = MemoryNote(
        kind="pattern", name="trajectory::book and close",
        content="intent: book a court and close it",
        embedding_hint="trajectory: book a court and close it",
        success_count=1,
    )
    profile = await upsert_note(await store.get(user_id), n2, store=store, user_id=user_id)
    pat = profile.active_notes("pattern")[0]
    assert pat.success_count >= 2, f"success_count={pat.success_count} (expected ≥2 after merge)"


@pytest.mark.asyncio
async def test_upsert_note_merges_repeated_workflow(store, user_id):
    """Same workflow run 5 times → 1 note with success_count=5."""
    for _ in range(5):
        n = MemoryNote(
            kind="workflow", name="workflow::book and close",
            content="intent: book a court and close it",
            embedding_hint="workflow: book a court and close it",
            workflow_steps=["create_expense", "close_expense"],
            success_count=1,
        )
        await upsert_note(await store.get(user_id), n, store=store, user_id=user_id)
    profile = await store.get(user_id)
    wfs = profile.active_notes("workflow")
    assert len(wfs) == 1
    assert wfs[0].success_count == 5, f"expected 5, got {wfs[0].success_count}"


# ── _should_merge unit tests ─────────────────────────────────────────────────


def test_should_merge_requires_same_kind():
    from cortexmem.note_evolution import _should_merge
    a = MemoryNote(kind="person", name="alice", content="x", embedding_hint="x")
    b = MemoryNote(kind="category", name="alice", content="x", embedding_hint="x")
    assert _should_merge(a, b) is False


def test_should_merge_requires_similar_name():
    from cortexmem.note_evolution import _should_merge
    a = MemoryNote(kind="person", name="alice", content="Often pays for booking",
                   embedding_hint="payer alice category booking")
    b = MemoryNote(kind="person", name="bob", content="Often pays for booking",
                   embedding_hint="payer bob category booking")
    assert _should_merge(a, b) is False


def test_should_merge_accepts_identical_text():
    from cortexmem.note_evolution import _should_merge
    a = MemoryNote(kind="person", name="alice", content="Often pays for booking",
                   embedding_hint="payer alice category booking")
    b = MemoryNote(kind="person", name="alice", content="Often pays for booking",
                   embedding_hint="payer alice category booking")
    assert _should_merge(a, b) is True


def test_should_merge_rejects_inactive():
    from cortexmem.note_evolution import _should_merge
    a = MemoryNote(kind="person", name="alice", content="x", embedding_hint="x")
    b = MemoryNote(kind="person", name="alice", content="x", embedding_hint="x",
                   valid_to=datetime.now(timezone.utc))
    assert _should_merge(a, b) is False


def test_string_similarity_identical():
    from cortexmem.note_evolution import _string_similarity
    assert _string_similarity("alice", "alice") == 1.0


def test_string_similarity_different():
    from cortexmem.note_evolution import _string_similarity
    assert _string_similarity("alice", "bob") < 0.3


def test_string_similarity_handles_none():
    from cortexmem.note_evolution import _string_similarity
    assert _string_similarity(None, "x") == 0.0
    assert _string_similarity("x", None) == 0.0
    assert _string_similarity(None, None) == 0.0
