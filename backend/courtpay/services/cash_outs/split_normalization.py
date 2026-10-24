"""Normalization of the split configuration carried by a cash-out payload.

One-off cash outs (``services/cash_outs/service.py``) and recurring
templates (``services/recurring/service.py``) accept the same line-item
split payload, so the rules for reading it live here once.
"""

from __future__ import annotations

import uuid

from courtpay.services.cash_outs.protocols import SplitStrategy


def normalize_split_type(
    split_type: str | None, strategies: dict[str, SplitStrategy]
) -> str:
    """Return the split type to apply, or raise for an unsupported one.

    A missing split type means ``equal``.
    """
    normalized = split_type or "equal"
    if normalized not in strategies:
        raise ValueError(f"Unsupported split type: {normalized}")
    return normalized


def normalize_split_values(raw_values: dict | None) -> dict[str, int] | None:
    """Canonicalise a per-member amount / percentage map.

    Member ids are normalised to their canonical UUID string form and
    every value to an int. An empty map means "not provided".
    """
    if not raw_values:
        return None

    normalized: dict[str, int] = {}
    for member_id, value in raw_values.items():
        normalized[str(uuid.UUID(str(member_id)))] = int(value)
    return normalized
