"""Slot-weighted equal splits.

A participant with more slots pays proportionally more of the line. The
allocation is the largest-remainder method, so the shares always sum to
the line subtotal; with one slot each it must reproduce the original
equal split exactly.
"""

import pytest

from courtpay.services.cash_outs.equal_split import MAX_TOTAL_SLOTS, EqualSplit


def _shares(total: int, ids: list[str], slots: dict[str, int]) -> dict[str, int]:
    return EqualSplit().calculate(total, ids, {"slots": slots})


def test_eleven_slots_across_ten_participants_split_proportionally():
    ids = [f"m{i}" for i in range(10)]
    slots = {member_id: 1 for member_id in ids}
    slots["m0"] = 2  # one participant brings a friend

    shares = _shares(1_000_000, ids, slots)

    assert shares == {
        "m0": 181_819,
        **{member_id: 90_909 for member_id in ids[1:]},
    }
    assert sum(shares.values()) == 1_000_000
    # Two slots means paying twice the share of a one-slot participant,
    # up to the one VND the largest remainders absorb.
    assert shares["m0"] - 2 * shares["m1"] <= 1


@pytest.mark.parametrize(
    ("total", "count"),
    [(500_000, 3), (100, 7), (1, 3), (2, 3), (999, 4), (7, 1), (0, 5)],
)
def test_all_one_slots_match_the_plain_equal_split(total: int, count: int):
    ids = [f"m{i}" for i in range(count)]
    plain = EqualSplit().calculate(total, ids)

    assert _shares(total, ids, {member_id: 1 for member_id in ids}) == plain
    assert _shares(total, ids, {}) == plain
    assert EqualSplit().calculate(total, ids, None) == plain


def test_partial_slot_map_defaults_missing_participants_to_one():
    ids = ["a", "b", "c", "d"]

    assert _shares(1001, ids, {"a": 2}) == {
        "a": 401,
        "b": 200,
        "c": 200,
        "d": 200,
    }


def test_remainder_goes_to_the_largest_fraction_not_the_first_participant():
    # T * w % W: a=2/5, and 1/5 for each of the three defaulted participants.
    assert _shares(1001, ["a", "b", "c", "d"], {"a": 2})["a"] == 401
    # Equal remainders fall back to participant order (a before b, b before c).
    assert _shares(2, ["a", "b", "c"], {"c": 2}) == {"a": 1, "b": 0, "c": 1}


@pytest.mark.parametrize(
    ("total", "slots"),
    [
        (0, {"a": 3, "b": 1}),
        (1, {"a": 3, "b": 1}),
        (2, {"a": 3, "b": 1}),
        (3, {"a": 3, "b": 1}),
        (1001, {"a": 2, "b": 2, "c": 1}),
        (123_456, {"a": 7, "b": 2, "c": 1}),
    ],
)
def test_shares_are_conserved_and_non_negative(total: int, slots: dict[str, int]):
    shares = _shares(total, list(slots), slots)

    assert sum(shares.values()) == total
    assert all(value >= 0 for value in shares.values())


@pytest.mark.parametrize(
    ("slots", "message"),
    [
        ({"m0": 0}, "integer"),
        ({"m0": -1}, "integer"),
        ({"m0": True}, "integer"),
        ({"m0": 1.5}, "integer"),
        ({"m0": 1001}, "integer"),
        ({"outsider": 1}, "non-participant"),
        ({"m0": 600, "m1": 600}, "cannot exceed"),
    ],
)
def test_invalid_slot_maps_are_rejected(slots: dict, message: str):
    with pytest.raises(ValueError, match=message):
        EqualSplit().calculate(100, ["m0", "m1"], {"slots": slots})


def test_total_slot_cap_is_one_thousand():
    assert MAX_TOTAL_SLOTS == 1000
    slots = {f"m{i}": 100 for i in range(10)}
    assert sum(slots.values()) == MAX_TOTAL_SLOTS
    assert sum(_shares(1000, list(slots), slots).values()) == 1000


def test_strategy_cap_counts_default_one_slots():
    from courtpay.services.cash_outs.equal_split import EqualSplit

    with pytest.raises(ValueError, match="Total slots cannot exceed"):
        EqualSplit().calculate(1000, ["a", "b", "c"], {"slots": {"a": 1000}})
