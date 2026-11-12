class CustomSplit:
    """Custom split strategy where each participant gets a specified amount.
    Config must contain 'amounts' dict mapping participant_id -> amount.
    """

    def calculate(
        self, total_amount: int, participant_ids: list[str], config: dict | None = None
    ) -> dict[str, int]:
        amounts = config.get("amounts", {}) if config else {}

        # Validate total
        total_from_config = sum(amounts.get(pid, 0) for pid in participant_ids)
        if total_from_config != total_amount:
            raise ValueError(
                f"Custom split amounts must sum to total: expected {total_amount}, got {total_from_config}"
            )

        # A negative share would credit one member at another's expense.
        negative = sorted(pid for pid, amount in amounts.items() if amount < 0)
        if negative:
            raise ValueError(f"Custom split amounts must not be negative: {negative}")

        # Build result, defaulting to 0 for missing participants
        result: dict[str, int] = {}
        for pid in participant_ids:
            result[pid] = amounts.get(pid, 0)

        return result
