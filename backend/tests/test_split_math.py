"""Property tests for the split arithmetic.

The bill-splitting maths is the app's ledger: every split must sum to the
amount it divides, and no participant may end up owing a negative share.
These cases come from an adversarial first-run audit.
"""

import pytest

from courtpay.services.cash_outs.custom_split import CustomSplit
from courtpay.services.cash_outs.equal_split import EqualSplit
from courtpay.services.cash_outs.percentage_split import PercentageSplit


def _ids(n: int) -> list[str]:
    return [f"m{i}" for i in range(n)]


@pytest.mark.parametrize("total", [0, 1, 2, 3, 7, 99, 100, 101, 10_000, 123_456])
@pytest.mark.parametrize("n", [1, 2, 3, 5, 7])
def test_equal_split_is_conserved(total: int, n: int):
    shares = EqualSplit().calculate(total, _ids(n))
    assert sum(shares.values()) == total
    assert all(value >= 0 for value in shares.values())


@pytest.mark.parametrize(
    ("percentages", "total"),
    [
        ([0, 26, 26, 26, 22], 2),
        ([0, 26, 26, 26, 22], 3),
        ([0, 26, 26, 26, 22], 101),
        ([1, 99], 1),
        ([1, 99], 3),
        ([33, 33, 34], 2),
        ([7, 13, 20, 60], 5),
        ([0, 0, 100], 1),
        ([10, 10, 10, 10, 10, 10, 10, 10, 10, 10], 7),
    ],
)
def test_percentage_split_is_conserved_and_non_negative(percentages, total):
    """Regression: [0,26,26,26,22] on 2 VND used to yield a -1 share."""
    ids = _ids(len(percentages))
    config = {"percentages": dict(zip(ids, percentages))}

    shares = PercentageSplit().calculate(total, ids, config)

    assert sum(shares.values()) == total
    assert all(value >= 0 for value in shares.values())
    # A 0% participant never gains or loses money.
    for pid, pct in zip(ids, percentages):
        if pct == 0:
            assert shares[pid] == 0


def test_percentage_split_requires_exactly_one_hundred():
    with pytest.raises(ValueError, match="sum to 100"):
        PercentageSplit().calculate(100, _ids(2), {"percentages": {"m0": 10, "m1": 10}})


@pytest.mark.parametrize(
    "percentages",
    [
        {"m0": 150, "m1": -50},  # sums to 100 but hands m1 a credit
        {"m0": 100, "m1": -1},
    ],
)
def test_percentage_split_rejects_negative_percentages(percentages):
    with pytest.raises(ValueError, match="must not be negative"):
        PercentageSplit().calculate(100, _ids(2), {"percentages": percentages})


def test_custom_split_rejects_negative_amounts():
    with pytest.raises(ValueError, match="must not be negative"):
        CustomSplit().calculate(100, _ids(2), {"amounts": {"m0": 200, "m1": -100}})


def test_custom_split_is_conserved():
    ids = _ids(3)
    shares = CustomSplit().calculate(1000, ids, {"amounts": {"m0": 0, "m1": 1, "m2": 999}})
    assert shares == {"m0": 0, "m1": 1, "m2": 999}
