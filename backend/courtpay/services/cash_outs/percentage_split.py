def _validate_percentages(percentages: dict, participant_ids: list[str]) -> None:
    """Ensure the configured percentages cover exactly 100% of the split."""
    total_pct = sum(percentages.get(pid, 0) for pid in participant_ids)
    if total_pct != 100:
        raise ValueError(f"Percentages must sum to 100: got {total_pct}")


def _compute_shares(
    total_amount: int, percentages: dict, participant_ids: list[str]
) -> dict[str, int]:
    """Compute each participant's rounded share of the total."""
    result: dict[str, int] = {}
    for pid in participant_ids:
        pct = percentages.get(pid, 0)
        share = round(total_amount * pct / 100)
        result[pid] = share
    return result


def _apply_rounding_remainder(
    result: dict[str, int], total_amount: int, participant_ids: list[str]
) -> None:
    """Adjust for rounding errors by giving the remainder to the first participant."""
    calculated_total = sum(result.values())
    if calculated_total != total_amount:
        diff = total_amount - calculated_total
        if participant_ids:
            result[participant_ids[0]] += diff


class PercentageSplit:
    """Percentage split strategy where each participant gets a percentage of total.
    Config must contain 'percentages' dict mapping participant_id -> percentage.
    """

    def calculate(
        self, total_amount: int, participant_ids: list[str], config: dict | None = None
    ) -> dict[str, int]:
        percentages = config.get("percentages", {}) if config else {}

        # Validate percentages sum to 100
        _validate_percentages(percentages, participant_ids)

        # Calculate shares with rounding
        result = _compute_shares(total_amount, percentages, participant_ids)

        # Adjust for rounding errors by giving remainder to first participant
        _apply_rounding_remainder(result, total_amount, participant_ids)

        return result
