"""User-facing memory API (profile read + correction).

Endpoints:
  - GET    /api/v1/profile                  — full profile (notes, lessons, scalars)
  - POST   /api/v1/profile/notes            — manually add a note (user-supplied)
  - DELETE /api/v1/profile/notes/{note_id}  — soft-delete a note
  - DELETE /api/v1/profile/lessons/{idx}   — remove a learned lesson by index
  - POST   /api/v1/profile/scalars          — patch scalar fields (language, etc.)

Auth: JWT (get_current_user). Keyed by authenticated user_id.
Rate limiting: 10 req/min/user (lightweight in-process sliding window).
"""
from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.agent.memory.setup import get_profile_store
from app.auth import get_current_user
from cortexmem.profile_store import MemoryNote


router = APIRouter(prefix="/v1/profile", tags=["profile"])


# ---- Rate limiting (in-process sliding window) ----

_RATE_WINDOW_SECONDS = 60
_RATE_MAX_REQUESTS = 10
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


def _check_rate(user_id: str) -> None:
    """Sliding-window rate limit. Raises 429 if exceeded."""
    now = time.monotonic()
    bucket = _rate_buckets[user_id]
    cutoff = now - _RATE_WINDOW_SECONDS
    while bucket and bucket[0] < cutoff:
        bucket.popleft()
    if len(bucket) >= _RATE_MAX_REQUESTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded: max {_RATE_MAX_REQUESTS} req/min/user",
        )
    bucket.append(now)


# ---- Request/response models ----


class NoteOut(BaseModel):
    """Single note as returned by the API."""

    id: str
    kind: str
    name: str
    content: str
    keywords: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    importance: float
    decay_profile: str
    links: list[str] = Field(default_factory=list)
    embedding_hint: str | None = None
    valid_from: str | None = None
    valid_to: str | None = None
    last_seen_at: str
    first_seen_at: str
    is_active: bool
    user_id_supplied: bool = False

    # kind-specific
    error_class: str | None = None
    error_signature: str | None = None
    args_fingerprint: str | None = None
    workflow_steps: list[str] | None = None
    success_count: int = 1
    default_value: Any | None = None


class ProfileResponse(BaseModel):
    """Full profile payload."""

    user_id: str
    version: int
    updated_at: str
    notes: list[NoteOut]
    learned_lessons: list[str]
    last_decay_at: str | None = None
    last_consolidation_at: str | None = None

    # scalars
    preferred_language: str
    last_used_bank_config_id: str | None = None
    auto_settle_after_close: bool
    auto_settle_samples: int
    auto_settle_accepts: int
    qr_compact_mode: bool

    # legacy (read-only)
    default_paid_by_name: str | None = None
    default_split_type: str | None = None
    common_participants: list[dict[str, Any]] = Field(default_factory=list)
    common_payers: list[dict[str, Any]] = Field(default_factory=list)
    common_categories: list[dict[str, Any]] = Field(default_factory=list)
    observed_patterns: list[str] = Field(default_factory=list)


class AddNoteRequest(BaseModel):
    """Manually add a user-supplied note."""

    kind: Literal[
        "preference", "person", "category", "pattern", "failure", "workflow", "lesson"
    ]
    name: str
    content: str = ""
    importance: float = Field(default=0.6, ge=0.0, le=1.0)
    decay_profile: Literal["episodic", "semantic", "procedural", "permanent"] = "semantic"
    keywords: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class PatchScalarsRequest(BaseModel):
    """Patch one or more scalar fields."""

    preferred_language: Literal["vi", "en"] | None = None
    qr_compact_mode: bool | None = None
    auto_settle_after_close: bool | None = None


# ---- Helpers ----


def _note_to_out(n: MemoryNote) -> NoteOut:
    return NoteOut(
        id=n.id,
        kind=n.kind,
        name=n.name,
        content=n.content,
        keywords=list(n.keywords or []),
        tags=list(n.tags or []),
        importance=float(n.importance),
        decay_profile=n.decay_profile,
        links=list(n.links or []),
        embedding_hint=n.embedding_hint,
        valid_from=n.valid_from.isoformat() if n.valid_from else None,
        valid_to=n.valid_to.isoformat() if n.valid_to else None,
        last_seen_at=n.last_seen_at.isoformat() if n.last_seen_at else "",
        first_seen_at=n.first_seen_at.isoformat() if n.first_seen_at else "",
        is_active=n.is_active(),
        user_id_supplied=bool(n.user_id_supplied),
        error_class=n.error_class,
        error_signature=n.error_signature,
        args_fingerprint=n.args_fingerprint,
        workflow_steps=list(n.workflow_steps) if n.workflow_steps else None,
        success_count=int(n.success_count or 0),
        default_value=n.default_value,
    )


def _counter_entries_to_dicts(entries: list[Any]) -> list[dict[str, Any]]:
    return [
        {
            "name": e.name,
            "count": int(getattr(e, "count", 0)),
            "last_seen_at": e.last_seen_at.isoformat() if getattr(e, "last_seen_at", None) else None,
        }
        for e in entries
    ]


# ---- Endpoints ----


@router.get("", response_model=ProfileResponse)
async def get_profile(
    user: dict = Depends(get_current_user),
) -> ProfileResponse:
    """Return the full UserSkillProfile for the authenticated user."""
    user_id = str(user["user_id"])
    _check_rate(user_id)
    store = get_profile_store()
    profile = await store.get(user_id)
    return ProfileResponse(
        user_id=user_id,
        version=profile.version,
        updated_at=profile.updated_at.isoformat(),
        notes=[_note_to_out(n) for n in profile.notes],
        learned_lessons=list(profile.learned_lessons),
        last_decay_at=profile.last_decay_at.isoformat() if profile.last_decay_at else None,
        last_consolidation_at=(
            profile.last_consolidation_at.isoformat() if profile.last_consolidation_at else None
        ),
        preferred_language=profile.preferred_language,
        last_used_bank_config_id=(
            str(profile.last_used_bank_config_id) if profile.last_used_bank_config_id else None
        ),
        auto_settle_after_close=profile.auto_settle_after_close,
        auto_settle_samples=profile.auto_settle_samples,
        auto_settle_accepts=profile.auto_settle_accepts,
        qr_compact_mode=profile.qr_compact_mode,
        default_paid_by_name=profile.default_paid_by_name,
        default_split_type=profile.default_split_type,
        common_participants=_counter_entries_to_dicts(profile.common_participants),
        common_payers=_counter_entries_to_dicts(profile.common_payers),
        common_categories=_counter_entries_to_dicts(profile.common_categories),
        observed_patterns=list(profile.observed_patterns),
    )


@router.post("/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
async def add_note(
    body: AddNoteRequest,
    user: dict = Depends(get_current_user),
) -> NoteOut:
    """Manually add a user-supplied note (e.g. "I prefer Alice to be payer for booking")."""
    user_id = str(user["user_id"])
    _check_rate(user_id)
    store = get_profile_store()
    try:
        note = MemoryNote(
            kind=body.kind,
            name=body.name,
            content=body.content,
            importance=body.importance,
            decay_profile=body.decay_profile,
            keywords=body.keywords,
            tags=body.tags,
            embedding_hint=body.content or body.name,
            user_id_supplied=True,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid note: {exc}"
        ) from exc
    profile = await store.upsert_note(user_id, note)
    saved = next((n for n in profile.notes if n.id == note.id), None) or note
    return _note_to_out(saved)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    note_id: str,
    user: dict = Depends(get_current_user),
) -> None:
    """Soft-delete a note (sets valid_to=now, importance=0)."""
    user_id = str(user["user_id"])
    _check_rate(user_id)
    try:
        uuid.UUID(note_id)  # validate format
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid note_id"
        ) from exc
    store = get_profile_store()
    profile = await store.get(user_id)
    if not any(n.id == note_id and n.is_active() for n in profile.notes):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Note not found"
        )
    await store.soft_delete_note(user_id, note_id)


@router.delete("/lessons/{idx}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lesson(
    idx: int,
    user: dict = Depends(get_current_user),
) -> None:
    """Remove a learned lesson by index in the user's lesson list."""
    user_id = str(user["user_id"])
    _check_rate(user_id)
    store = get_profile_store()
    profile = await store.get(user_id)
    if idx < 0 or idx >= len(profile.learned_lessons):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lesson index out of range (have {len(profile.learned_lessons)} lessons)",
        )
    lesson = profile.learned_lessons[idx]
    await store.remove_lesson(user_id, lesson)


@router.patch("/scalars", response_model=ProfileResponse)
async def patch_scalars(
    body: PatchScalarsRequest,
    user: dict = Depends(get_current_user),
) -> ProfileResponse:
    """Patch scalar profile fields (language, QR mode, auto-settle flag)."""
    user_id = str(user["user_id"])
    _check_rate(user_id)
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update"
        )
    store = get_profile_store()
    await store.patch(user_id, updates)
    return await get_profile(user=user)
