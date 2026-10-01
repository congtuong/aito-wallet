"""Reusable phone-field validator for request schemas.

Centralises the API contract: incoming phones are normalised to E.164 at the
router boundary so every downstream service and model receives the same
canonical shape. Invalid input fails fast with a 422 instead of silently
collapsing to ``NULL`` inside the model layer.
"""
from __future__ import annotations

from typing import Annotated

from pydantic import BeforeValidator

from app.utils.phone import to_e164


def _normalize_phone(value: str | None) -> str | None:
    """``BeforeValidator`` hook for Pydantic phone fields.

    Empty / None → None. Anything that parses to E.164 → canonical form.
    Anything else → ``ValueError`` (FastAPI surfaces this as 422).
    """
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Phone must be a string")
    stripped = value.strip()
    if not stripped:
        return None
    normalized = to_e164(stripped)
    if normalized is None:
        raise ValueError(
            f"Invalid phone number: {value!r}. Must be a valid E.164 number."
        )
    return normalized


PhoneStr = Annotated[str | None, BeforeValidator(_normalize_phone)]
"""Use as ``phone: PhoneStr = None`` on inbound request bodies."""