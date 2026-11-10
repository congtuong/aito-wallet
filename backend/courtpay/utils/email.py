"""Email normalization for member rows.

Emails are stored lower-cased and trimmed. The schema layer validates the
shape (``EmailStr``); this module makes the storage form canonical so the
case-insensitive lookup and the per-tenant uniqueness index agree.
"""

from __future__ import annotations


def normalize_email(value: str | None) -> str | None:
    """Return the canonical storage form (trimmed, lower-cased), or None."""
    if value is None:
        return None
    normalized = value.strip().lower()
    return normalized or None
