"""Equal split, optionally weighted by participant slots.

A slot is one share unit: a participant with two slots pays twice the
share of a participant with one. Without slots every participant weighs
the same, which is the original equal split.
"""

from __future__ import annotations

from courtpay.schemas.line_item_slots import MAX_TOTAL_SLOTS


class EqualSplit:
    """Equal split strategy where amount is divided equally among participants.

    Without slots the amount is divided by the participant count and the
    remainder is distributed 1 to each of the first participants. With
    slots each participant's weight is their slot count and the leftover
    VND go to the largest fractional parts (participant order breaks ties).
    """

    def calculate(
        self, total_amount: int, participant_ids: list[str], config: dict | None = None
    ) -> dict[str, int]:
        if not participant_ids:
            return {}

        slots = _read_slots(config)
        if slots is None:
            return _split_evenly(total_amount, participant_ids)
        _validate_slots(slots, participant_ids)
        if all(count == 1 for count in slots.values()):
            return _split_evenly(total_amount, participant_ids)
        return _split_by_slots(total_amount, participant_ids, slots)


def _read_slots(config: dict | None) -> dict[str, int] | None:
    """Return the slot map carried by ``config``, or ``None`` when absent."""
    if not config:
        return None
    slots = config.get("slots")
    if not slots:
        return None
    if not isinstance(slots, dict):
        raise TypeError("Slots must map participant ids to slot counts")
    return slots


def _validate_slots(slots: dict[str, int], participant_ids: list[str]) -> None:
    """Reject a slot map the request layer should already have rejected."""
    allowed = set(participant_ids)
    for member_id, count in slots.items():
        _assert_slot_entry(member_id, count, allowed)
    missing = len(allowed - set(slots))
    if sum(slots.values()) + missing > MAX_TOTAL_SLOTS:
        raise ValueError(f"Total slots cannot exceed {MAX_TOTAL_SLOTS}")


def _is_slot_count(count: object) -> bool:
    # ``bool`` is an ``int`` subclass; ``True`` must not silently mean a slot.
    return (
        isinstance(count, int)
        and not isinstance(count, bool)
        and 1 <= count <= MAX_TOTAL_SLOTS
    )


def _assert_slot_entry(
    member_id: str, count: object, participant_ids: set[str]
) -> None:
    if member_id not in participant_ids:
        raise ValueError(f"Slots contain a non-participant: {member_id}")
    if not _is_slot_count(count):
        raise ValueError(
            f"Slots for {member_id} must be an integer between 1 and {MAX_TOTAL_SLOTS}"
        )


def _split_evenly(total_amount: int, participant_ids: list[str]) -> dict[str, int]:
    """The original equal split: remainder to the first participants."""
    share = total_amount // len(participant_ids)
    remainder = total_amount % len(participant_ids)

    result: dict[str, int] = {}
    for i, pid in enumerate(participant_ids):
        amount = share
        if i < remainder:
            amount += 1
        result[pid] = amount

    return result


def _split_by_slots(
    total_amount: int, participant_ids: list[str], slots: dict[str, int]
) -> dict[str, int]:
    """Weighted largest-remainder split.

    ``base_i = T * w_i // W``; the leftover VND go to the largest
    remainders, ties broken by participant order. The shares always sum
    to ``T`` and are never negative for a non-negative ``T``.
    """
    weights = [slots.get(pid, 1) for pid in participant_ids]
    total_weight = sum(weights)

    shares = [total_amount * weight // total_weight for weight in weights]
    remainders = [total_amount * weight % total_weight for weight in weights]
    leftover = total_amount - sum(shares)

    # Leftover is smaller than the participant count: each dropped
    # fractional part is below 1 VND.
    ranked = sorted(
        range(len(participant_ids)),
        key=lambda index: (-remainders[index], index),
    )
    for index in ranked[:leftover]:
        shares[index] += 1

    return dict(zip(participant_ids, shares, strict=True))
