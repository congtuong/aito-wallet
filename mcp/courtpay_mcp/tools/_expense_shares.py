"""Splitting an expense between participants.

The share arithmetic: equal, custom and percentage splits, and how a
discount is taken off the shares.
"""

from collections import defaultdict
from fractions import Fraction
from typing import Any
import uuid


def _member_totals(line_item_shares: list[dict[str, int]]) -> dict[str, int]:
    """Total each member's share across every line item."""
    member_totals: dict[str, int] = {}
    for shares in line_item_shares:
        for member_id, share_amount in shares.items():
            member_totals[member_id] = member_totals.get(member_id, 0) + share_amount
    return member_totals


def _allocate_discount(
    member_totals: dict[str, int], discount_amount: int
) -> dict[str, int]:
    """Split the discount across members proportionally to their totals.

    The integer division leaves a remainder of a few units; those go to the
    first members in a stable order so the discount always sums to exactly
    ``discount_amount``.
    """
    member_discounts: dict[str, int] = {}
    assigned_discount = 0
    gross_total = sum(member_totals.values())
    ordered_member_ids = sorted(member_totals)
    for member_id in ordered_member_ids:
        member_discount = member_totals[member_id] * discount_amount // gross_total
        member_discounts[member_id] = member_discount
        assigned_discount += member_discount

    remainder = discount_amount - assigned_discount
    for member_id in ordered_member_ids:
        if remainder <= 0:
            break
        member_discounts[member_id] += 1
        remainder -= 1

    return member_discounts


def _apply_discount_to_share_maps(
    line_item_shares: list[dict[str, int]],
    discount_amount: int,
) -> list[dict[str, int]]:
    if discount_amount <= 0:
        return line_item_shares

    member_totals = _member_totals(line_item_shares)

    gross_total = sum(member_totals.values())
    if gross_total <= 0:
        return line_item_shares

    member_discounts = _allocate_discount(member_totals, discount_amount)

    adjusted_shares = [
        {member_id: share_amount for member_id, share_amount in shares.items()}
        for shares in line_item_shares
    ]
    _reduce_shares_by_member_discounts(adjusted_shares, member_discounts)

    return adjusted_shares


def _reduce_shares_by_member_discounts(
    adjusted_shares: list[dict[str, int]],
    member_discounts: dict[str, int],
) -> None:
    """Subtract each member's allocated discount from their share amounts."""
    remaining_member_discounts = dict(member_discounts)
    for shares in adjusted_shares:
        for member_id in sorted(shares):
            reduction = min(
                shares[member_id], remaining_member_discounts.get(member_id, 0)
            )
            shares[member_id] -= reduction
            remaining_member_discounts[member_id] = (
                remaining_member_discounts.get(member_id, 0) - reduction
            )


def _aggregate_shares(line_item_shares: list[dict[str, int]]) -> dict[uuid.UUID, int]:
    totals: defaultdict[uuid.UUID, int] = defaultdict(int)
    for shares in line_item_shares:
        for member_id, share_amount in shares.items():
            totals[uuid.UUID(member_id)] += share_amount
    return dict(totals)


def _equal_shares(total_amount: int, participant_ids: list[str]) -> dict[str, int]:
    """Split ``total_amount`` equally, spreading the remainder one unit each."""
    share = total_amount // len(participant_ids)
    remainder = total_amount % len(participant_ids)

    result = {}
    for i, pid in enumerate(participant_ids):
        amount = share
        if i < remainder:
            amount += 1
        result[pid] = amount
    return result


MAX_TOTAL_SLOTS = 1000


def _is_valid_slot_count(count: object) -> bool:
    return isinstance(count, int) and not isinstance(count, bool) and count >= 1


def _validate_slot_entries(slots: dict[str, int], allowed: set[str]) -> None:
    for member_id, count in slots.items():
        if member_id not in allowed:
            raise ValueError(
                f"participant_slots contains a non-participant: {member_id}"
            )
        if not _is_valid_slot_count(count):
            raise ValueError(f"participant_slots[{member_id}] must be an integer >= 1")


def _validate_slot_total(slots: dict[str, int], allowed: set[str]) -> None:
    missing = len(allowed - set(slots))
    if sum(slots.values()) + missing > MAX_TOTAL_SLOTS:
        raise ValueError(f"Total slots cannot exceed {MAX_TOTAL_SLOTS}")


def _validate_participant_slots(
    slots: dict[str, int] | None,
    participant_ids: list[str],
    split_type: str,
) -> None:
    """Reject slots on a non-equal split or a malformed slot map."""
    if slots is None:
        return
    if not isinstance(slots, dict):
        raise ValueError("participant_slots must map participant ids to integers")
    if split_type != "equal":
        raise ValueError("participant_slots is only supported for equal splits")
    allowed = set(participant_ids)
    _validate_slot_entries(slots, allowed)
    _validate_slot_total(slots, allowed)


def _slot_shares(
    total_amount: int,
    participant_ids: list[str],
    slots: dict[str, int],
) -> dict[str, int]:
    """Split ``total_amount`` in proportion to each participant's slots.

    A slot is a share unit: ``total_amount * slots_i // total_slots``. The
    units lost to integer division go to the largest remainders, ties broken
    by participant order, so the shares always sum to ``total_amount``. With
    one slot each this is exactly ``_equal_shares``.
    """
    weights = {pid: slots.get(pid, 1) for pid in participant_ids}
    total_slots = sum(weights.values())

    result: dict[str, int] = {}
    remainders: dict[str, int] = {}
    for pid in participant_ids:
        weighted = total_amount * weights[pid]
        result[pid] = weighted // total_slots
        remainders[pid] = weighted % total_slots

    leftover = total_amount - sum(result.values())
    ordered = sorted(
        enumerate(participant_ids),
        key=lambda indexed_pid: (-remainders[indexed_pid[1]], indexed_pid[0]),
    )
    for _, pid in ordered[:leftover]:
        result[pid] += 1
    return result


def _custom_shares(
    participant_ids: list[str], custom_splits: dict[str, int] | None
) -> dict[str, int]:
    """Take each participant's share verbatim from the custom split map."""
    if not custom_splits:
        raise ValueError("Custom split requires custom_splits dict")
    if any(amount < 0 for amount in custom_splits.values()):
        raise ValueError("Custom split amounts cannot be negative")
    # Convert name-based splits to ID-based
    return {pid: custom_splits.get(pid, 0) for pid in participant_ids}


def _apply_percentage_rounding(
    result: dict[str, int],
    total_amount: int,
    participant_ids: list[str],
) -> None:
    """Absorb the rounding drift of a percentage split into the first share."""
    calculated_total = sum(result.values())
    if calculated_total != total_amount and participant_ids:
        diff = total_amount - calculated_total
        result[participant_ids[0]] += diff


def _percentage_shares(
    total_amount: int,
    participant_ids: list[str],
    custom_splits: dict[str, int] | None,
) -> dict[str, int]:
    """Split ``total_amount`` by percentage, absorbing rounding drift."""
    if not custom_splits:
        raise ValueError("Percentage split requires custom_splits dict")

    # Validate percentages are non-negative and sum to 100
    if any(pct < 0 for pct in custom_splits.values()):
        raise ValueError("Percentages cannot be negative")
    total_pct = sum(custom_splits.get(pid, 0) for pid in participant_ids)
    if total_pct != 100:
        raise ValueError(f"Percentages must sum to 100: got {total_pct}")

    # Calculate shares
    result = {}
    for pid in participant_ids:
        pct = custom_splits.get(pid, 0)
        # Exact integer math: no float ever enters the money path.
        share = round(Fraction(total_amount * pct, 100))
        result[pid] = share

    # Adjust for rounding errors
    _apply_percentage_rounding(result, total_amount, participant_ids)

    return result


def _equal_split(
    total_amount: int, participant_ids: list[str], slots: dict[str, int] | None
) -> dict[str, int]:
    if slots:
        return _slot_shares(total_amount, participant_ids, slots)
    return _equal_shares(total_amount, participant_ids)


def calculate_shares(
    total_amount: int,
    participant_ids: list[str],
    split_type: str,
    custom_splits: dict[str, int] | None = None,
    slots: dict[str, int] | None = None,
) -> dict[str, int]:
    """Calculate share amounts based on split type.

    Args:
        total_amount: Total expense amount
        participant_ids: List of participant member IDs (as strings)
        split_type: One of 'equal', 'custom', 'percentage'
        custom_splits: For 'custom': dict of name -> amount
                       For 'percentage': dict of name -> percentage
        slots: For 'equal' only: dict of participant ID -> slot count. A
               participant without an entry takes one slot. Absent or all-1
               slots reproduce the plain equal split exactly.

    Returns:
        Dict mapping participant ID to their share amount
    """
    _validate_participant_slots(slots, participant_ids, split_type)

    if split_type == "equal":
        return _equal_split(total_amount, participant_ids, slots)
    if split_type == "custom":
        shares = _custom_shares(participant_ids, custom_splits)
        # The custom split must account for the whole total, exactly as
        # the dry-run validator requires (_validate_custom_split_total).
        total_split = sum(shares.values())
        if total_split != total_amount:
            raise ValueError(
                f"Custom split must sum to {total_amount:,} VND; got {total_split:,} VND."
            )
        return shares
    if split_type == "percentage":
        return _percentage_shares(total_amount, participant_ids, custom_splits)
    raise ValueError(f"Unknown split_type: {split_type}")


def _expense_shares_list(
    participants: list[Any], shares_by_id: dict[str, int]
) -> list[dict[str, Any]]:
    """Pair each computed share with its member's display name."""
    participant_lookup = {str(p.id): p for p in participants}
    return [
        {
            "member_id": pid,
            "name": participant_lookup[pid].name,
            "amount": amount,
        }
        for pid, amount in shares_by_id.items()
    ]


def _build_shares_list(
    overall_participants: dict[str, object],
    participant_shares: dict[uuid.UUID, int],
) -> list[dict]:
    """Build the shares payload with member name resolution."""
    return [
        {
            "member_id": str(mid),
            "name": overall_participants[str(mid)].name,
            "amount": amount,
        }
        for mid, amount in participant_shares.items()
    ]
