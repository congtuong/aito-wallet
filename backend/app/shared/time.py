"""Timestamp helpers — single source of truth for "now" and tz normalization.

All ``DateTime(timezone=True)`` columns round-trip tz-aware datetimes on
Postgres, but SQLite (test DB) drops tzinfo on read. The naive-UTC
convention we used previously blew up on Postgres any time a service
held a column value in memory and tried to compare it to a freshly
computed "now". The helpers below keep writes tz-aware and reads safe
on either backend.

Rules:

- Writes to a ``DateTime(timezone=True)`` column → ``now_utc()`` (aware).
- Reads back from a column → may be aware (Postgres) or naive (SQLite).
- In-Python compare against "now" → call ``to_naive_utc(value)`` first,
  or compare with ``datetime.now(NAIVE_UTC)`` after ``now_naive_utc()``.
- For display (ISO 8601) or iCal ``dtstamp``, ``now_utc().isoformat()``
  is canonical — round-trips through Postgres as-is.
"""

from __future__ import annotations

from datetime import datetime, timezone


def now_utc() -> datetime:
    """Return current time as tz-aware UTC. Use for writes to
    ``DateTime(timezone=True)`` columns and for ISO/iCal serialization."""
    return datetime.now(timezone.utc)


def now_naive_utc() -> datetime:
    """Return current time as tz-naive UTC. Use for in-Python compares
    against column values that may have been read back naive (SQLite)
    or after ``to_naive_utc()`` normalization (Postgres)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_naive_utc(value: datetime | None) -> datetime | None:
    """Drop tzinfo from a column value so it can be compared to
    ``now_naive_utc()`` on either backend. Returns ``None`` for
    ``None`` so call sites can chain ``if (v := to_naive_utc(x))``."""
    if value is None:
        return None
    return value.replace(tzinfo=None) if value.tzinfo is not None else value
