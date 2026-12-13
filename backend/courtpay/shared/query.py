"""Query-string helpers shared by list endpoints."""

from __future__ import annotations


def split_statuses(raw: str | None) -> list[str] | None:
    """Parse a comma-separated status list into the values to exclude.

    An empty or whitespace-only value means "no exclusion" (``None``), so a
    client that always sends the parameter still gets the unfiltered list.
    """
    if not raw:
        return None
    values = [value.strip() for value in raw.split(",") if value.strip()]
    return values or None
