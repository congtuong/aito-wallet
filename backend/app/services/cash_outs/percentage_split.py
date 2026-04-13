from app.services.cash_outs.protocols import SplitStrategy


class PercentageSplit:
    """Percentage split strategy where each participant gets a percentage of total.
    Config must contain 'percentages' dict mapping participant_id -> percentage.
    """

    def calculate(
        self, total_amount: int, participant_ids: list[str], config: dict | None = None
    ) -> dict[str, int]:
        percentages = config.get("percentages", {}) if config else {}

        # Validate percentages sum to 100
        total_pct = sum(percentages.get(pid, 0) for pid in participant_ids)
        if total_pct != 100:
            raise ValueError(
                f"Percentages must sum to 100: got {total_pct}"
            )

        # Calculate shares with rounding
        result: dict[str, int] = {}
        for pid in participant_ids:
            pct = percentages.get(pid, 0)
            share = round(total_amount * pct / 100)
            result[pid] = share

        # Adjust for rounding errors by giving remainder to first participant
        calculated_total = sum(result.values())
        if calculated_total != total_amount:
            diff = total_amount - calculated_total
            if participant_ids:
                result[participant_ids[0]] += diff

        return result
