from app.services.cash_outs.protocols import SplitStrategy


class EqualSplit:
    """Equal split strategy where amount is divided equally among participants.
    Remainder is distributed 1 to each of the first participants.
    """

    def calculate(
        self, total_amount: int, participant_ids: list[str], config: dict | None = None
    ) -> dict[str, int]:
        if not participant_ids:
            return {}

        share = total_amount // len(participant_ids)
        remainder = total_amount % len(participant_ids)

        result: dict[str, int] = {}
        for i, pid in enumerate(participant_ids):
            amount = share
            if i < remainder:
                amount += 1
            result[pid] = amount

        return result
