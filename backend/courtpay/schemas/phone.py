"""Reusable phone-field normaliser for request schemas.

Centralises the API contract: incoming phones are normalised to E.164 at the
router boundary so every downstream service and model receives the same
canonical shape.

SECURITY: this normaliser is **silent on invalid input** (collapses to
``NULL``). Returning 422 for an unparseable phone would leak which values are
valid VN numbers — an attacker iterating ``0911234567..0911234599`` could
map the phone space by watching the response code. By collapsing silently,
the response body and status are identical for valid vs invalid phones;
only the stored column distinguishes them, and the storage layer is not
visible to the caller. Pair this with the per-endpoint rate limiter so the
throughput stays bounded.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BeforeValidator

from courtpay.utils.phone import to_e164


def _normalize_phone(value: str | None) -> str | None:
    """``BeforeValidator`` hook for Pydantic phone fields.

    Empty / None / unparseable → None (silent collapse — no 422).
    Anything that parses to E.164 → canonical form.
    """
    if value is None:
        return None
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped:
        return None
    return to_e164(stripped)


PhoneStr = Annotated[str | None, BeforeValidator(_normalize_phone)]
"""Use as ``phone: PhoneStr = None`` on inbound request bodies."""
