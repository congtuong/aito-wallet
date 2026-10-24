"""User-facing preferences API.

Replaces the legacy `/api/v1/profile` surface. After the agno 3.x
`learning=True` migration, episodic / semantic memory lives in agno's
Learning tables — the front-end no longer reads notes, lessons, or counter
entries. This router exposes only the small set of scalar preferences the
agent reads every turn (language, last-used bank config, auto-settle flag,
QR mode, close_expense counters).

Endpoints:
  - GET   /api/v1/preferences        — return the user's scalar preferences
  - PATCH /api/v1/preferences        — patch scalar fields

Auth: JWT (get_current_user). Keyed by authenticated user_id.
Rate limiting: 10 req/min/user (in-process sliding window).
"""
from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from courtpay_agents.agent.preferences.store import get_prefs, patch_prefs
from courtpay_agents.auth import get_current_user


router = APIRouter(prefix="/v1/preferences", tags=["preferences"])


# ---- Rate limiting (in-process sliding window) ----

_RATE_WINDOW_SECONDS = 60
_RATE_MAX_REQUESTS = 10
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


def _check_rate(user_id: uuid.UUID) -> None:
    """Sliding-window rate limit. Raises 429 if exceeded."""
    key = str(user_id)
    now = time.monotonic()
    bucket = _rate_buckets[key]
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


class PreferencesResponse(BaseModel):
    """Flat scalar preferences payload."""

    user_id: str
    preferred_language: Literal["vi", "en"]
    last_used_bank_config_id: str | None = None
    auto_settle_after_close: bool
    auto_settle_samples: int
    auto_settle_accepts: int
    qr_compact_mode: bool


class PatchPreferences(BaseModel):
    """Patch one or more scalar fields. None = no change."""

    preferred_language: Literal["vi", "en"] | None = None
    last_used_bank_config_id: uuid.UUID | None = None
    auto_settle_after_close: bool | None = None
    qr_compact_mode: bool | None = None


# ---- Endpoints ----


@router.get("", response_model=PreferencesResponse)
async def read_preferences(
    user: dict = Depends(get_current_user),
) -> PreferencesResponse:
    """Return the user's scalar preferences."""
    user_id = user["user_id"]
    _check_rate(user_id)
    prefs = await get_prefs(user_id)
    return PreferencesResponse(**prefs)


@router.patch("", response_model=PreferencesResponse)
async def update_preferences(
    body: PatchPreferences,
    user: dict = Depends(get_current_user),
) -> PreferencesResponse:
    """Patch scalar preference fields. Empty body returns current state."""
    user_id = user["user_id"]
    _check_rate(user_id)
    updates: dict[str, Any] = body.model_dump(exclude_unset=True)
    if updates:
        # last_used_bank_config_id is a UUID; coerce to str for the store.
        if "last_used_bank_config_id" in updates:
            bc = updates["last_used_bank_config_id"]
            updates["last_used_bank_config_id"] = str(bc) if bc is not None else None
        prefs = await patch_prefs(user_id, updates)
    else:
        prefs = await get_prefs(user_id)
    return PreferencesResponse(**prefs)
