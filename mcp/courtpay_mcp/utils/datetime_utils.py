"""Shared datetime helpers for MCP tools."""

from datetime import datetime


def parse_iso_datetime(value: str | None) -> datetime | None:
    """Parse an ISO-8601 string into a ``datetime``.

    Accepts a trailing ``Z`` as UTC. Returns ``None`` for ``None`` or empty input.
    Raises ``ValueError`` for unparseable strings.
    """
    if value is None or value == "":
        return None
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
