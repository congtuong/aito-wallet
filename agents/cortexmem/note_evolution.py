"""Note evolution orchestrator (A-Mem style).

Coordinates the full `upsert_note` pipeline:
  1. Find or create target note by (kind, name)
  2. Embed `embedding_hint` text (or hash-based fallback for tests)
  3. Find candidate links via cosine similarity
  4. Generate / refine attributes via LLMExtractor (or fallback)
  5. Cascade evolution to linked notes (depth=2, skip recently-evolved)
  6. Touch + persist

Also exports:
  - `llm_render_profile(profile, budget_tokens)` — LLM-driven compact render
  - `consolidate_profile_via_llm(profile)` — LLM-driven dedup/prune/rewrite
  - `apply_temporal_decay(profile)` — per-note half-life decay
  - `cluster_trajectories(profile)` — merge similar pattern notes (Phase E.4)
"""
from __future__ import annotations

import hashlib
import math
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any, Iterable

from cortexmem.profile_store import (
    MemoryNote,
    NoteKind,
    UserSkillProfile,
    normalize_note_name,
)


# ---- embedding fallback (hash-based deterministic for tests) ----

_EMBED_DIM = 64


def _hash_embed(text: str) -> list[float]:
    """Deterministic pseudo-embedding for tests / no-API-key mode.

    Not semantically meaningful; only used for cosine similarity comparisons
    that pass through `_cosine`. The real OpenAI embedder produces meaningful
    vectors; the fallback just lets tests exercise the link-finding pipeline
    without network access.
    """
    if not text:
        return [0.0] * _EMBED_DIM
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    # Expand to _EMBED_DIM floats in [-1, 1]
    out: list[float] = []
    for i in range(_EMBED_DIM):
        byte = digest[i % len(digest)]
        out.append((byte / 127.5) - 1.0)
    # L2-normalize
    norm = math.sqrt(sum(x * x for x in out)) or 1.0
    return [x / norm for x in out]


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    return dot  # both inputs are L2-normalized


# ---- link finding ----

def _find_links(
    new_embedding: list[float],
    existing_notes: Iterable[MemoryNote],
    *,
    top_k: int = 3,
    threshold: float = 0.7,
    fallback_threshold: float = 0.5,
) -> list[str]:
    """Return ids of top-K existing notes with cosine > threshold.

    Drops threshold to fallback_threshold if profile has < 10 notes.
    """
    existing = list(existing_notes)
    active_threshold = fallback_threshold if len(existing) < 10 else threshold

    scored: list[tuple[float, str]] = []
    for n in existing:
        if not n.is_active() or not n.embedding_hint:
            continue
        n_emb = _hash_embed(n.embedding_hint)
        score = _cosine(new_embedding, n_emb)
        if score >= active_threshold:
            scored.append((score, n.id))

    scored.sort(key=lambda t: -t[0])
    return [nid for _, nid in scored[:top_k]]


# ---- LLM attribute generation (best-effort) ----

async def _maybe_generate_attrs(
    llm_extractor: Any,
    note: MemoryNote,
    linked: list[MemoryNote],
) -> None:
    """Populate note.content/keywords/tags/importance via LLM if available.

    Mutates `note` in-place. No-op if LLM unavailable or fails.
    """
    if llm_extractor is None:
        return
    if not hasattr(llm_extractor, "generate_note_attrs"):
        return

    linked_context = [
        {
            "kind": ln.kind,
            "name": ln.name,
            "content": ln.content,
            "importance": ln.importance,
        }
        for ln in linked[:5]
    ]
    try:
        attrs = await llm_extractor.generate_note_attrs(
            kind=note.kind,
            name=note.name,
            raw_content=note.embedding_hint or note.name,
            linked_context=linked_context,
        )
    except Exception:
        return
    if not attrs:
        return

    note.content = attrs.get("content", note.content) or note.content
    note.keywords = list(attrs.get("keywords") or [])
    note.tags = list(attrs.get("tags") or [])
    if "importance" in attrs:
        note.importance = float(attrs["importance"])


# ---- cascade evolution ----

async def _cascade_evolve(
    note: MemoryNote,
    profile: UserSkillProfile,
    llm_extractor: Any,
    *,
    depth: int = 2,
    now: datetime | None = None,
) -> None:
    """Bump last_seen_at + maybe re-prompt LLM on each linked note.

    Skips notes that have been evolved within the last hour.
    """
    now = now or datetime.now(timezone.utc)
    one_hour_ago = now.timestamp() - 3600

    for linked_id in note.links:
        linked = next((n for n in profile.notes if n.id == linked_id), None)
        if linked is None or not linked.is_active():
            continue
        linked.last_seen_at = now
        # Skip if recently evolved
        if (
            linked.last_evolution_at
            and linked.last_evolution_at.timestamp() >= one_hour_ago
        ):
            continue
        linked.last_evolution_at = now
        # Re-prompt LLM with new context (if available)
        if depth > 0 and llm_extractor is not None:
            await _maybe_generate_attrs(llm_extractor, linked, [note])


# ---- semantic merge (hot-path clustering) ----

_MERGE_THRESHOLD = 0.92  # SequenceMatcher ratio; 0..1 (require near-identical)
_NAME_MERGE_THRESHOLD = 0.8  # Name similarity floor for merge consideration
# Kind groups that count success_count (clusters) vs kinds that count raw repeats.
_CLUSTER_KINDS = {"workflow", "pattern", "failure"}
# Kinds where semantic merge is safe (similar content = same concept).
# Failure notes are EXCLUDED: each error message is a distinct signal we want
# to preserve verbatim so recurring failures cluster naturally over time.
_MERGEABLE_KINDS = {"preference", "person", "category", "pattern", "workflow"}


def _string_similarity(a: str | None, b: str | None) -> float:
    """Quick SequenceMatcher ratio. 1.0 = identical, 0.0 = totally different.

    No LLM, no embedder — works in hash mode and LLM mode alike. Good enough
    for catching near-duplicates that differ only by 1-2 words.
    """
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _should_merge(
    incoming: MemoryNote, existing: MemoryNote, threshold: float = _MERGE_THRESHOLD
) -> bool:
    """Decide if `incoming` is a near-duplicate of `existing` (same kind)."""
    if incoming.kind != existing.kind:
        return False
    if incoming.kind not in _MERGEABLE_KINDS:
        return False
    if not existing.is_active():
        return False
    # Name must also be similar (typo / synonym) — prevents "alice" ↔ "bob" merge
    # when their templated embedding_hints happen to be close.
    name_sim = _string_similarity(incoming.name, existing.name)
    if name_sim < _NAME_MERGE_THRESHOLD:
        return False
    # Text similarity (embedding_hint or content)
    if incoming.embedding_hint and existing.embedding_hint:
        sim = _string_similarity(incoming.embedding_hint, existing.embedding_hint)
        if sim >= threshold:
            return True
    if incoming.content and existing.content:
        sim = _string_similarity(incoming.content, existing.content)
        if sim >= threshold:
            return True
    return False


def _merge_into(
    existing: MemoryNote, incoming: MemoryNote, now: datetime
) -> None:
    """Fold incoming into existing. Mutates existing in-place.

    Bumps last_seen_at, importance, success_count (if applicable), and
    merges keywords/tags (deduped, capped).
    """
    existing.last_seen_at = now
    existing.importance = min(1.0, existing.importance + 0.05)
    if existing.kind in _CLUSTER_KINDS:
        existing.success_count = (existing.success_count or 0) + (
            incoming.success_count or 1
        )
    # Merge keywords + tags
    for k in ("keywords", "tags"):
        merged = list(dict.fromkeys(
            (getattr(existing, k) or []) + (getattr(incoming, k) or [])
        ))
        setattr(existing, k, merged[:5])
    # If incoming has richer content, replace (don't soft-close)
    if incoming.content and len(incoming.content) > len(existing.content or ""):
        existing.content = incoming.content


def _find_merge_candidate(
    note: MemoryNote, profile: UserSkillProfile, threshold: float = _MERGE_THRESHOLD
) -> MemoryNote | None:
    """Find an active note of the same kind whose text is ≥threshold similar to `note`."""
    for n in profile.active_notes(note.kind):
        if _should_merge(note, n, threshold):
            return n
    return None


# ---- main entry point ----

async def upsert_note(
    profile: UserSkillProfile,
    note: MemoryNote,
    *,
    store: Any = None,                # passed so caller can persist after evolution
    llm_extractor: Any = None,
    embedder: Any = None,             # Optional[Embedder] — if None, use hash fallback
    user_id: str | None = None,
    now: datetime | None = None,
) -> UserSkillProfile:
    """Full A-Mem upsert pipeline. Mutates profile.notes + index, returns it.

    Steps:
      1. Normalize name, set valid_from
      2. Embed embedding_hint
      3. Find/create target via store (or in-place if no store)
      4. Find candidate links (cosine) against active notes
      5. LLM attribute generation (if available)
      6. Cascade evolution (depth=2)
      7. Persist via store.upsert_note(user_id, note) if store given
    """
    now = now or datetime.now(timezone.utc)
    note.name = normalize_note_name(note.name)
    if note.valid_from is None:
        note.valid_from = now
    if note.embedding_hint is None:
        note.embedding_hint = note.content or note.name
    note.last_seen_at = now
    note.first_seen_at = note.first_seen_at or now

    # 1. embed
    if embedder is not None and hasattr(embedder, "embed"):
        try:
            new_emb = await embedder.embed(note.embedding_hint)
        except Exception:
            new_emb = _hash_embed(note.embedding_hint)
    else:
        new_emb = _hash_embed(note.embedding_hint)

    # 2a. Semantic merge: if a similar active note exists, fold into it.
    # Catches near-duplicates that differ by (kind, name) but mean the same thing
    # (e.g., "alice" + "alice2" both with embedding_hint "payer alice category booking").
    # Runs BEFORE the name-based lookup so we don't accumulate synonyms.
    if note.embedding_hint or note.content:
        merge_target = _find_merge_candidate(note, profile)
        if merge_target is not None and merge_target.id != note.id:
            _merge_into(merge_target, note, now)
            profile._rebuild_index()
            if store is not None and user_id is not None:
                return await store.save(user_id, profile)
            return profile

    # 2b. find/create target by (kind, name)
    target = profile.get_note(note.kind, note.name)
    if target is None:
        # brand-new note
        target = note.model_copy(deep=True)
        target.id = note.id
        profile.notes.append(target)
    else:
        # existing active note: copy attributes from incoming note + touch
        target.last_seen_at = now
        if note.content and note.content != target.content:
            # material content change → soft-close old, append new
            target.valid_to = now
            target.importance = max(0.0, target.importance * 0.5)
            new_note = note.model_copy(deep=True)
            new_note.id = target.id  # reuse id for clean chain
            profile.notes.append(new_note)
            target = new_note
        else:
            # same content → bump importance slightly
            target.importance = min(1.0, target.importance + 0.05)
            for k in ("keywords", "tags"):
                incoming = list(getattr(note, k) or [])
                existing = list(getattr(target, k) or [])
                merged = list(dict.fromkeys(existing + incoming))
                setattr(target, k, merged[:5])

    # 3. find links
    target.links = _find_links(
        new_emb,
        (n for n in profile.notes if n.id != target.id),
    )

    # 4. LLM attribute gen
    linked_notes = [
        n for n in profile.notes
        if n.id in target.links and n.is_active()
    ]
    await _maybe_generate_attrs(llm_extractor, target, linked_notes)

    # 5. cascade
    target.last_evolution_at = now
    await _cascade_evolve(
        target, profile, llm_extractor, depth=2, now=now,
    )

    # 6. rebuild index
    profile._rebuild_index()

    # 7. persist
    if store is not None and user_id is not None:
        return await store.save(user_id, profile)
    return profile


# ---- LLM-rendered profile (hot path) ----

DEFAULT_PROFILE_RENDER_PROMPT = """Render these user memory notes as a compact markdown block for an LLM agent's system prompt.

Notes (JSON):
{notes_json}

Target budget: ~{budget_tokens} tokens.

Rules:
- Group by kind: workflows, patterns, people, categories, failures, lessons
- Show top items by importance (drop importance < 0.2 unless failures)
- For each note: `- {name}: {content} [imp=X.XX]`
- For failures: show 1-2 max with error signature
- For workflows/patterns: show steps inline
- Output ONLY the markdown block, no preamble
"""


async def llm_render_profile(
    profile: UserSkillProfile,
    *,
    budget_tokens: int = 600,
    llm_extractor: Any = None,
) -> str | None:
    """LLM-driven compact render. Returns None if LLM unavailable / fails.

    Caller falls back to `profile.to_compact_prompt()` on None.
    """
    if llm_extractor is None or not hasattr(llm_extractor, "_client"):
        return None

    active = profile.active_notes()
    if not active:
        return None

    notes_json = _serialize_notes_for_render(active)
    prompt = DEFAULT_PROFILE_RENDER_PROMPT.format(
        notes_json=notes_json[:4000],
        budget_tokens=budget_tokens,
    )
    try:
        raw = await llm_extractor._call(prompt)
        return raw.strip()[: budget_tokens * 4]  # rough char cap
    except Exception:
        return None


def _serialize_notes_for_render(notes: list[MemoryNote]) -> str:
    import json
    out = []
    for n in notes:
        out.append({
            "id": n.id,
            "kind": n.kind,
            "name": n.name,
            "content": n.content,
            "importance": round(n.importance, 2),
            "workflow_steps": n.workflow_steps,
            "error_signature": n.error_signature,
            "error_class": n.error_class,
            "success_count": n.success_count,
        })
    return json.dumps(out, ensure_ascii=False, default=str)


# ---- consolidation (LLM-driven) ----

async def consolidate_profile_via_llm(
    profile: UserSkillProfile,
    *,
    llm_extractor: Any = None,
    store: Any = None,
    user_id: str | None = None,
) -> UserSkillProfile:
    """Run LLM-driven consolidation: merge dups, drop stale, rewrite.

    No-op if no LLM or no notes. Otherwise mutates profile and persists.
    """
    if llm_extractor is None or not hasattr(llm_extractor, "consolidate_notes"):
        return profile
    active = profile.active_notes()
    if not active:
        return profile

    notes_for_prompt = [
        {
            "id": n.id,
            "kind": n.kind,
            "name": n.name,
            "content": n.content,
            "importance": round(n.importance, 2),
            "success_count": n.success_count,
            "last_seen_at": n.last_seen_at.isoformat(),
        }
        for n in active
    ]
    try:
        result = await llm_extractor.consolidate_notes(notes_for_prompt)
    except Exception:
        return profile
    if not result:
        return profile

    keep_ids = set(result.get("keep_ids") or [])
    merged = result.get("merged") or []
    dropped = result.get("dropped_reasons") or []

    # Apply: drop notes not in keep_ids (and not replaced by merged)
    merged_keys = {(m["kind"], m["name"]) for m in merged if m.get("kind") and m.get("name")}
    for n in list(profile.notes):
        if not n.is_active():
            continue
        if n.id in keep_ids:
            continue
        # if a merged note replaces this one, drop it
        if (n.kind, n.name) in merged_keys:
            n.valid_to = datetime.now(timezone.utc)
            n.importance = 0.0

    # Insert merged notes
    for m in merged:
        try:
            new_note = MemoryNote(
                kind=m["kind"],
                name=normalize_note_name(m["name"]),
                content=str(m.get("content", ""))[:500],
                importance=float(m.get("importance", 0.5)),
            )
            profile.notes.append(new_note)
        except Exception:
            continue

    profile._rebuild_index()
    profile.last_consolidation_at = datetime.now(timezone.utc)

    if store is not None and user_id is not None:
        return await store.save(user_id, profile)
    return profile


# ---- trajectory clustering (Phase E.4) ----

def cluster_trajectories(
    profile: UserSkillProfile,
    *,
    similarity_threshold: float = 0.85,
    min_cluster: int = 3,
) -> int:
    """Merge similar pattern notes by intent cosine similarity.

    Returns number of merges performed. Operates in-place; caller persists.
    """
    patterns = [n for n in profile.active_notes("pattern")]
    if len(patterns) < min_cluster:
        return 0

    parent = list(range(len(patterns)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(len(patterns)):
        for j in range(i + 1, len(patterns)):
            a_emb = _hash_embed(patterns[i].embedding_hint or patterns[i].content)
            b_emb = _hash_embed(patterns[j].embedding_hint or patterns[j].content)
            if _cosine(a_emb, b_emb) >= similarity_threshold:
                union(i, j)

    clusters: dict[int, list[MemoryNote]] = {}
    for i, n in enumerate(patterns):
        clusters.setdefault(find(i), []).append(n)

    merges = 0
    for cluster in clusters.values():
        if len(cluster) < min_cluster:
            continue
        # merge into first; sum success_count
        head = cluster[0]
        total = sum(c.success_count for c in cluster)
        head.success_count = total
        # soft-close the rest
        for c in cluster[1:]:
            c.valid_to = datetime.now(timezone.utc)
            c.importance = 0.0
            merges += 1

    if merges:
        profile._rebuild_index()
    return merges
