"""UserSkillProfile — per-user preference + memory store.

A-Mem style flexible linked-note memory. The profile carries:
  - A flat list of `MemoryNote` entries (the primary store)
  - Fast-path scalar fields (language, last bank config, auto-settle flag)
  - Legacy counter fields (common_participants, common_categories) — kept for
    backward compat; new code should use `notes` + `upsert_note` instead.

The note graph supports:
  - LLM-generated attributes (content/keywords/tags/importance)
  - Cosine-similarity links between related notes
  - Temporal validity (`valid_from` / `valid_to`) for conflict resolution
  - LLM-driven evolution via `upsert_note` (see cortexmem/note_evolution.py)
  - Periodic consolidation + decay (see scheduler.py)

Storage: file-based JSON (test/dev) or Postgres JSONB (prod). Keyed by user_id.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field


# ---- Memory Note (A-Mem style) ----

NoteKind = Literal[
    "preference",   # language, default payer, default split
    "person",       # co-player / payer (single kind; payer vs player via context)
    "category",     # expense category
    "pattern",      # proven trajectory (multi-tool success)
    "failure",      # tool error (with error_class + signature)
    "workflow",     # multi-tool success sequence
    "lesson",       # self-critique lesson (also stored in learned_lessons)
]

DecayProfileStr = Literal["episodic", "semantic", "procedural", "permanent"]


class MemoryNote(BaseModel):
    """A single structured memory node in the user's note graph.

    Notes are LLM-generated where possible (content/keywords/tags/importance).
    New notes link to related existing notes via cosine similarity of their
    `embedding_hint` text. Existing notes are touched + may be evolved when
    linked notes are upserted.
    """

    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    kind: NoteKind
    name: str                                # canonical key (lowercased+trimmed)
    content: str = ""                        # LLM-generated 1-sentence description
    keywords: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    importance: float = 0.5                  # 0..1, decays over time
    last_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    first_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_evolution_at: datetime | None = None
    decay_profile: DecayProfileStr = "semantic"
    links: list[str] = Field(default_factory=list)
    embedding_hint: str | None = None

    # kind-specific
    error_class: str | None = None           # failures
    error_signature: str | None = None
    args_fingerprint: str | None = None
    workflow_steps: list[str] | None = None  # workflows / patterns
    success_count: int = 1                   # workflows / patterns
    default_value: Any | None = None         # preferences
    user_id_supplied: bool = False           # true if user wrote via API

    # temporal validity (None = currently active)
    valid_from: datetime | None = None
    valid_to: datetime | None = None

    def is_active(self) -> bool:
        return self.valid_to is None


# ---- Legacy counter entry (kept for backward compat) ----

class CounterEntry(BaseModel):
    """Legacy name → frequency counter. New code uses MemoryNote instead."""
    name: str
    count: int = 1
    last_seen_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# ---- Profile ----

class UserSkillProfile(BaseModel):
    """Compact learned profile for a single authenticated user.

    Primary store: `notes` (list of MemoryNote, A-Mem style graph).
    Legacy fields retained for backward compat; new code reads/writes `notes`.
    """

    # --- primary store (A-Mem) ---
    notes: list[MemoryNote] = Field(default_factory=list)
    note_index: dict[str, str] = Field(default_factory=dict)   # "{kind}::{name}" -> id
    learned_lessons: list[str] = Field(default_factory=list)   # top 15
    last_decay_at: datetime | None = None
    last_consolidation_at: datetime | None = None

    # --- fast-path scalars ---
    preferred_language: Literal["vi", "en"] = "vi"
    last_used_bank_config_id: uuid.UUID | None = None
    auto_settle_after_close: bool = True
    auto_settle_samples: int = 0          # how many offers shown
    auto_settle_accepts: int = 0          # how many accepted
    qr_compact_mode: bool = False

    # --- legacy fields (deprecated; mirror to notes when present) ---
    default_paid_by_name: str | None = None
    default_split_type: Literal["equal", "custom", "percentage"] | None = None
    common_participants: list[CounterEntry] = Field(default_factory=list)
    common_payers: list[CounterEntry] = Field(default_factory=list)   # NEW split
    common_categories: list[CounterEntry] = Field(default_factory=list)
    observed_patterns: list[str] = Field(default_factory=list)

    # --- bookkeeping ---
    version: int = 1
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # ---- helpers ----

    def active_notes(self, kind: NoteKind | None = None) -> list[MemoryNote]:
        """Return currently-active notes, optionally filtered by kind."""
        out = [n for n in self.notes if n.is_active()]
        if kind is not None:
            out = [n for n in out if n.kind == kind]
        return out

    def get_note(self, kind: str, name: str) -> MemoryNote | None:
        """O(1) lookup via note_index."""
        nid = self.note_index.get(_note_key(kind, name))
        if nid is None:
            return None
        for n in self.notes:
            if n.id == nid and n.is_active():
                return n
        return None

    def _rebuild_index(self) -> None:
        """Recompute note_index from notes (call after bulk import)."""
        self.note_index = {
            _note_key(n.kind, n.name): n.id
            for n in self.notes
            if n.is_active()
        }

    def to_compact_prompt(
        self,
        *,
        recency_days: int = 90,
        max_notes: int = 12,
        max_failures: int = 3,
        max_workflows: int = 2,
        max_lessons: int = 5,
        max_patterns: int = 3,
    ) -> str:
        """Render profile as a compact markdown block for the agent prompt.

        Recency-weighted: `importance * (1 - days_since_seen / recency_days)`
        (clamped >= 0). Cap total tokens ~600.
        """
        lines: list[str] = ["## User Skill Profile (learned)"]
        lines.append(f"- Language: {self.preferred_language}")
        if self.default_paid_by_name:
            lines.append(f"- Default payer: {self.default_paid_by_name}")
        if self.default_split_type:
            lines.append(f"- Default split: {self.default_split_type}")
        if self.auto_settle_after_close:
            lines.append("- After close_expense, proactively offer to generate settlement QR.")

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(days=recency_days)

        # ---- notes (active, recency-weighted) ----
        active = [n for n in self.active_notes() if n.last_seen_at >= cutoff]
        # exclude pure failures (handled separately) and lessons (handled separately)
        eligible = [
            n for n in active
            if n.kind not in ("failure", "lesson", "workflow", "pattern")
        ]
        eligible.sort(key=_recency_sort_key, reverse=True)
        for n in eligible[:max_notes]:
            seen = max(1, (now - n.last_seen_at).days // 7)  # weeks since
            lines.append(
                f"- {n.name} ({n.kind}): {n.content} "
                f"[imp={n.importance:.2f}, last={seen}w]"
            )

        # ---- workflows (active) ----
        wfs = sorted(
            self.active_notes("workflow"),
            key=lambda n: n.success_count,
            reverse=True,
        )[:max_workflows]
        if wfs:
            lines.append("- Workflows that usually work:")
            for w in wfs:
                steps = " → ".join(w.workflow_steps or [])
                lines.append(f"  - {w.name}: {steps} (×{w.success_count})")

        # ---- patterns (proven trajectories) ----
        pats = sorted(
            self.active_notes("pattern"),
            key=lambda n: n.success_count,
            reverse=True,
        )[:max_patterns]
        if pats:
            lines.append("- Proven trajectories:")
            for p in pats:
                snippet = p.content.splitlines()[0] if p.content else ""
                lines.append(f"  - {snippet} (×{p.success_count})")

        # ---- failures (top by importance, with recency) ----
        fails = sorted(
            self.active_notes("failure"),
            key=lambda n: n.importance,
            reverse=True,
        )[:max_failures]
        if fails:
            lines.append("- Avoid these mistakes:")
            for f in fails:
                lines.append(
                    f"  - {f.name} ({f.error_class}): {f.error_signature}"
                )

        # ---- lessons (deduped strings) ----
        if self.learned_lessons:
            lines.append("- Lessons learned:")
            for lesson in self.learned_lessons[:max_lessons]:
                lines.append(f"  - {lesson}")

        # ---- legacy observed patterns (still useful) ----
        if self.observed_patterns:
            lines.append("- Observed patterns:")
            for p in self.observed_patterns[:3]:
                lines.append(f"  - {p}")

        # ---- legacy counter fields (still rendered for backward compat) ----
        if self.common_payers:
            top = ", ".join(f"{p.name} ({p.count})" for p in self.common_payers[:5])
            lines.append(f"- Frequent payers: {top}")
        if self.common_participants:
            top = ", ".join(f"{p.name} ({p.count})" for p in self.common_participants[:5])
            lines.append(f"- Frequent co-players: {top}")
        if self.common_categories:
            top = ", ".join(f"{c.name} ({c.count})" for c in self.common_categories[:5])
            lines.append(f"- Common expense categories: {top}")

        return "\n".join(lines)


def _recency_sort_key(n: MemoryNote) -> float:
    """Recency-weighted importance. Higher = render first."""
    now = datetime.now(timezone.utc)
    days = max(0, (now - n.last_seen_at).days)
    return n.importance * max(0.0, 1.0 - days / 90.0)


def _note_key(kind: str, name: str) -> str:
    """Canonical lookup key: kind + lowercased+trimmed name."""
    return f"{kind}::{str(name).strip().lower()}"


def normalize_note_name(name: str) -> str:
    """Lowercase + trim + collapse whitespace for note name dedup."""
    return " ".join(str(name).strip().lower().split())


# ---- Protocol ----

class UserProfileStore(Protocol):
    """Backend-agnostic profile store. Implementations: file (test) and postgres (prod).

    All methods are async because the postgres backend needs async I/O.
    """

    async def get(self, user_id: str) -> UserSkillProfile: ...
    async def save(self, user_id: str, profile: UserSkillProfile) -> UserSkillProfile: ...
    async def patch(self, user_id: str, updates: dict[str, Any]) -> UserSkillProfile: ...

    # --- note graph (primary write path) ---
    async def upsert_note(self, user_id: str, note: MemoryNote) -> UserSkillProfile: ...
    async def get_note(self, user_id: str, kind: str, name: str) -> MemoryNote | None: ...
    async def list_notes(self, user_id: str, kind: str | None = None) -> list[MemoryNote]: ...
    async def soft_delete_note(self, user_id: str, note_id: str) -> UserSkillProfile: ...

    # --- maintenance ---
    async def consolidate(self, user_id: str) -> UserSkillProfile: ...
    async def apply_decay(self, user_id: str) -> UserSkillProfile: ...

    # --- lessons (top-level field, not notes) ---
    async def add_lesson(self, user_id: str, lesson: str, max_lessons: int = 15) -> UserSkillProfile: ...
    async def remove_lesson(self, user_id: str, lesson: str) -> UserSkillProfile: ...

    # --- legacy (kept for backward compat) ---
    async def increment_counter(
        self,
        user_id: str,
        field: Literal["common_participants", "common_payers", "common_categories"],
        item_name: str,
        by: int = 1,
    ) -> UserSkillProfile: ...
    async def add_pattern(
        self, user_id: str, pattern: str, max_patterns: int = 10
    ) -> UserSkillProfile: ...


def _empty_profile() -> UserSkillProfile:
    return UserSkillProfile()


# Counter fields that may be patched/incremented (legacy).
_COUNTER_FIELDS = ("common_participants", "common_payers", "common_categories")


# ---- File backend ----

class FileUserProfileStore:
    """File-backed profile store keyed by user_id.

    Used for tests and single-replica dev. Production should use
    PostgresUserProfileStore (profile_store_pg.py) for multi-replica safety.
    """

    def __init__(self, base_path: str | Path) -> None:
        self._base = Path(base_path)

    def _path_for(self, user_id: str) -> Path:
        uuid.UUID(user_id)  # raises if not UUID
        return self._base / f"{user_id}.json"

    async def get(self, user_id: str) -> UserSkillProfile:
        path = self._path_for(user_id)
        if not path.exists():
            return _empty_profile()
        raw = path.read_text(encoding="utf-8")
        try:
            data = json.loads(raw)
            profile = UserSkillProfile.model_validate(data)
            profile._rebuild_index()
            return profile
        except (json.JSONDecodeError, ValueError):
            return _empty_profile()

    async def save(self, user_id: str, profile: UserSkillProfile) -> UserSkillProfile:
        profile = profile.model_copy(deep=True)
        profile.version += 1
        profile.updated_at = datetime.now(timezone.utc)
        profile._rebuild_index()
        await self._write_atomic(user_id, profile.model_dump(mode="json"))
        return profile

    async def patch(
        self,
        user_id: str,
        updates: dict[str, Any],
    ) -> UserSkillProfile:
        current = await self.get(user_id)
        data = current.model_dump()
        for key, value in updates.items():
            if value is None:
                data.pop(key, None)
            else:
                data[key] = value
        updated = UserSkillProfile.model_validate(data)
        return await self.save(user_id, updated)

    # ---- note graph ops ----

    async def upsert_note(self, user_id: str, note: MemoryNote) -> UserSkillProfile:
        """Insert or replace a note by (kind, name). Soft-conflicts via valid_to.

        Caller (note_evolution.py) is responsible for cosine link finding and
        LLM attribute generation. This method only handles:
          1. Dedup by (kind, name) on active note → bump last_seen_at + importance
          2. If a different note is being inserted for an existing (kind, name)
             → soft-close the old one (valid_to=now) and append the new one
          3. Append + index + save
        """
        profile = await self.get(user_id)
        note.name = normalize_note_name(note.name)
        if note.embedding_hint is None:
            note.embedding_hint = note.content or note.name
        if note.valid_from is None:
            note.valid_from = datetime.now(timezone.utc)

        key = _note_key(note.kind, note.name)
        existing_id = profile.note_index.get(key)
        if existing_id:
            # find the existing active note
            existing = next(
                (n for n in profile.notes if n.id == existing_id and n.is_active()),
                None,
            )
            if existing is not None:
                # Same active note → just touch + bump importance slightly
                existing.last_seen_at = note.last_seen_at
                existing.importance = min(1.0, existing.importance + 0.05)
                if note.content and note.content != existing.content:
                    # material change → soft-close + insert new
                    existing.valid_to = datetime.now(timezone.utc)
                    existing.importance *= 0.5
                    profile.notes.append(note)
                return await self.save(user_id, profile)

        # New note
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
        """Stub: real implementation in note_evolution.py consolidate_notes().

        File backend default = no-op (file is single-replica, cron does the work).
        """
        return await self.get(user_id)

    async def apply_decay(self, user_id: str) -> UserSkillProfile:
        """Multiply importance of all active notes by half-life decay factor."""
        from cortexmem.base import DecayProfile
        from cortexmem.decay import DecayEngine

        profile = await self.get(user_id)
        now = datetime.now(timezone.utc)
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
        if not lesson:
            return profile
        if lesson in profile.learned_lessons:
            return profile
        profile.learned_lessons = [lesson, *profile.learned_lessons][:max_lessons]
        return await self.save(user_id, profile)

    async def remove_lesson(self, user_id: str, lesson: str) -> UserSkillProfile:
        profile = await self.get(user_id)
        profile.learned_lessons = [l for l in profile.learned_lessons if l != lesson]
        return await self.save(user_id, profile)

    # ---- legacy (backward compat) ----

    async def increment_counter(
        self,
        user_id: str,
        field: Literal["common_participants", "common_payers", "common_categories"],
        item_name: str,
        by: int = 1,
    ) -> UserSkillProfile:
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
        fd, tmp_path = tempfile.mkstemp(
            dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, path)
        except Exception:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise
