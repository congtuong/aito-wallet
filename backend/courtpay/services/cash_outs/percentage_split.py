"""Percentage splits, allocated by largest remainder.

Rounding a percentage share with ``round()`` and dumping the leftover on the
first participant can push that participant below zero: a 2 VND bill split
``[0, 26, 26, 26, 22]`` used to produce ``[-1, 1, 1, 1, 0]``. A negative
share is not a rounding artefact the rest of the system can absorb — it is
stored on the line split, shown to members, and makes the cash-out
unclosable (the transfer service rejects non-positive amounts).

Largest-remainder (Hamilton) allocation avoids that: every participant gets
their floor, and the remaining units go to the largest fractional parts. The
result always sums to the total and every share is non-negative.
"""


def _validate_percentages(percentages: dict, participant_ids: list[str]) -> None:
    """Ensure the configured percentages are non-negative and cover exactly 100%."""
    negative = sorted(pid for pid, pct in percentages.items() if pct < 0)
    if negative:
        raise ValueError(f"Percentages must not be negative: {negative}")
    total_pct = sum(percentages.get(pid, 0) for pid in participant_ids)
    if total_pct != 100:
        raise ValueError(f"Percentages must sum to 100: got {total_pct}")


def _allocate(
    total_amount: int, percentages: dict, participant_ids: list[str]
) -> dict[str, int]:
    """Allocate ``total_amount`` by percentage without losing or inventing a unit."""
    positions = {pid: index for index, pid in enumerate(participant_ids)}
    shares: dict[str, int] = {}
    remainders: dict[str, int] = {}
    for pid in participant_ids:
        weight = total_amount * percentages.get(pid, 0)
        shares[pid] = weight // 100
        remainders[pid] = weight % 100

    leftover = total_amount - sum(shares.values())
    # Largest fractional part first; ties keep the caller's order so the
    # result is deterministic for a given participant list.
    ranked = sorted(
        participant_ids,
        key=lambda pid: (-remainders[pid], positions[pid]),
    )
    for pid in ranked[:leftover]:
        shares[pid] += 1
    return shares


class PercentageSplit:
    """Percentage split strategy where each participant gets a percentage of total.
    Config must contain 'percentages' dict mapping participant_id -> percentage.
    """

    def calculate(
        self, total_amount: int, participant_ids: list[str], config: dict | None = None
    ) -> dict[str, int]:
        percentages = config.get("percentages", {}) if config else {}

        _validate_percentages(percentages, participant_ids)
        return _allocate(total_amount, percentages, participant_ids)
