from typing import Protocol, runtime_checkable


@runtime_checkable
class SplitStrategy(Protocol):
    """Protocol for cash out split calculation strategies."""

    def calculate(
        self, total_amount: int, participant_ids: list[str], config: dict | None = None
    ) -> dict[str, int]:
        """Calculate share per participant for a single line item."""
        ...
