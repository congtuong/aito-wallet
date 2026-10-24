"""Per-user scalar preferences store.

Backed by the `user_skill_profiles` SQLAlchemy table. After the agno 3.x
`learning=True` migration, this store only carries the few domain-specific
hot preferences the agent reads every turn (language, last-used bank config,
auto-settle flag, QR mode) plus the close_expense accept/reject counters
that drive the auto-settle flag's learning rule.

Episodic memory lives in agno's Learning tables; nothing here stores notes,
lessons, patterns, or counter entries. Profile writes are best-effort: a
failure here MUST NOT break the agent run.
"""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import SQLAlchemyError

# Import the module, not the name, so conftest can swap the engine and
# async_session_maker at runtime without us holding a stale reference.
from courtpay_agents import database as _db
from courtpay_agents.models.user_skill_profile import UserSkillProfile


# Allowed scalar fields. Anything else is rejected to avoid typos writing
# dead columns.
_EDITABLE_FIELDS: frozenset[str] = frozenset({
    "preferred_language",
    "last_used_bank_config_id",
    "auto_settle_after_close",
    "auto_settle_samples",
    "auto_settle_accepts",
    "qr_compact_mode",
})


async def get_prefs(user_id: uuid.UUID | str) -> dict[str, Any]:
    """Return the user's preferences as a flat dict.

    Creates a row with all defaults if none exists, so callers always get a
    full payload (no `None` keys).
    """
    uid = uuid.UUID(str(user_id))
    try:
        async with _db.async_session_maker() as session:
            row = await session.get(UserSkillProfile, uid)
            if row is None:
                row = UserSkillProfile(user_id=uid)
                session.add(row)
                await session.commit()
                await session.refresh(row)
            return _row_to_dict(row)
    except SQLAlchemyError:
        # Best-effort: return defaults if the DB is unhappy. Never raise from a
        # preference read inside the agent loop.
        return _default_dict(uid)


def _filter_editable(updates: dict[str, Any] | None) -> dict[str, Any]:
    """Keep only the known editable scalar fields."""
    return {k: v for k, v in (updates or {}).items() if k in _EDITABLE_FIELDS}


async def _write_prefs(uid: uuid.UUID, safe_updates: dict[str, Any]) -> bool:
    """Insert-or-update the user's preference row.

    Returns True when the write succeeded, False on a DB failure.
    """
    # Always provide a profile blob so sqlite/aiosqlite doesn't try to
    # bind `dict` for NOT NULL JSON columns during the column-list path
    # of pg_insert (column-list path doesn't pick up Python defaults).
    insert_values = {**safe_updates, "profile": {}}
    update_values = {**safe_updates}
    try:
        async with _db.async_session_maker() as session:
            stmt = (
                pg_insert(UserSkillProfile)
                .values(user_id=uid, **insert_values)
                .on_conflict_do_update(
                    index_elements=[UserSkillProfile.user_id],
                    set_=update_values,
                )
            )
            await session.execute(stmt)
            await session.commit()
    except SQLAlchemyError:
        # Best-effort: surface defaults on DB failure. Never raise from a
        # preference write inside the agent loop.
        return False
    return True


async def patch_prefs(
    user_id: uuid.UUID | str,
    updates: dict[str, Any],
) -> dict[str, Any]:
    """Patch scalar fields. Unknown keys are ignored. Returns the post-patch dict.

    Insert-or-update: a row is created if missing. Empty `updates` is a no-op
    that still returns the current state.
    """
    uid = uuid.UUID(str(user_id))
    safe_updates = _filter_editable(updates)
    if safe_updates:
        if not await _write_prefs(uid, safe_updates):
            return _default_dict(uid)
    return await get_prefs(uid)


def _row_to_dict(row: UserSkillProfile) -> dict[str, Any]:
    return {
        "user_id": str(row.user_id),
        "preferred_language": row.preferred_language,
        "last_used_bank_config_id": (
            str(row.last_used_bank_config_id) if row.last_used_bank_config_id else None
        ),
        "auto_settle_after_close": row.auto_settle_after_close,
        "auto_settle_samples": int(row.auto_settle_samples),
        "auto_settle_accepts": int(row.auto_settle_accepts),
        "qr_compact_mode": row.qr_compact_mode,
    }


def _default_dict(uid: uuid.UUID) -> dict[str, Any]:
    return {
        "user_id": str(uid),
        "preferred_language": "vi",
        "last_used_bank_config_id": None,
        "auto_settle_after_close": True,
        "auto_settle_samples": 0,
        "auto_settle_accepts": 0,
        "qr_compact_mode": False,
    }
