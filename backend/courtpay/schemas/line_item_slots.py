"""Validation shared by every line-item payload that can carry slots.

A slot is a share unit: a member with two slots pays twice the equal share.
Slots only make sense for an equal split, every selected participant defaults
to one slot, and the total is capped so one line cannot be used to amplify
allocation work or overflow the int columns.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping

MAX_TOTAL_SLOTS = 1000


def _is_valid_slot_count(count: object) -> bool:
    return isinstance(count, int) and not isinstance(count, bool) and count >= 1


def _validate_slot_entries(slots: Mapping[str, int], allowed: set[str]) -> None:
    for member_id, count in slots.items():
        if member_id not in allowed:
            raise ValueError(
                f"participant_slots contains a non-participant: {member_id}"
            )
        if not _is_valid_slot_count(count):
            raise ValueError(f"participant_slots[{member_id}] must be an integer >= 1")


def _validate_slot_total(slots: Mapping[str, int], allowed: set[str]) -> None:
    missing = len(allowed - set(slots))
    if sum(slots.values()) + missing > MAX_TOTAL_SLOTS:
        raise ValueError(f"Total slots cannot exceed {MAX_TOTAL_SLOTS}")


def validate_participant_slots(
    slots: Mapping[str, int] | None,
    *,
    split_type: str,
    participant_ids: list[uuid.UUID],
) -> None:
    """Reject slots on a non-equal split or a malformed slot map."""
    if slots is None:
        return
    if split_type != "equal":
        raise ValueError("participant_slots is only supported for equal splits")
    allowed = {str(participant_id) for participant_id in participant_ids}
    _validate_slot_entries(slots, allowed)
    _validate_slot_total(slots, allowed)
