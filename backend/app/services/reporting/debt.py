"""Debt simplification algorithm.

This module implements a pure algorithm to simplify debt relationships
by removing intermediate parties and canceling out opposite transactions.
"""

import uuid
from collections import defaultdict
from typing import Protocol


class Debt(Protocol):
    """Protocol for debt entry."""

    from_member_id: uuid.UUID
    to_member_id: uuid.UUID
    amount: int


def simplify_debts(debts: list[Debt]) -> list[dict[str, uuid.UUID | int]]:
    """Simplify debt relationships by removing intermediate parties.

    This algorithm:
    1. Calculates net balance for each member (total owed - total owed to them)
    2. Members with negative net balance owe money
    3. Members with positive net balance are owed money
    4. Matches them up to minimize transactions

    Args:
        debts: List of debt entries with from_member_id, to_member_id, amount

    Returns:
        Simplified list of debt entries with minimal transactions
    """
    # Calculate net balance for each member
    net_balances: dict[uuid.UUID, int] = defaultdict(int)

    for debt in debts:
        if debt["amount"] <= 0:
            continue  # Skip zero or negative amounts

        # debtor owes money (negative)
        net_balances[debt["from_member_id"]] -= debt["amount"]
        # creditor is owed money (positive)
        net_balances[debt["to_member_id"]] += debt["amount"]

    # Separate debtors (owe money) and creditors (owed money)
    debtors: list[tuple[uuid.UUID, int]] = [
        (member_id, -balance)
        for member_id, balance in net_balances.items()
        if balance < 0
    ]
    creditors: list[tuple[uuid.UUID, int]] = [
        (member_id, balance)
        for member_id, balance in net_balances.items()
        if balance > 0
    ]

    # Match debtors to creditors
    simplified: list[dict[str, uuid.UUID | int]] = []

    i = 0  # debtor index
    j = 0  # creditor index

    while i < len(debtors) and j < len(creditors):
        debtor_id, debtor_owes = debtors[i]
        creditor_id, creditor_is_owed = creditors[j]

        # The amount to transfer is the minimum of what debtor owes and creditor is owed
        amount = min(debtor_owes, creditor_is_owed)

        if amount > 0:
            simplified.append(
                {
                    "from_member_id": debtor_id,
                    "to_member_id": creditor_id,
                    "amount": amount,
                }
            )

        # Update remaining amounts
        debtor_owes -= amount
        creditor_is_owed -= amount

        # Move to next debtor if current one is settled
        if debtor_owes == 0:
            i += 1
        else:
            debtors[i] = (debtor_id, debtor_owes)

        # Move to next creditor if current one is settled
        if creditor_is_owed == 0:
            j += 1
        else:
            creditors[j] = (creditor_id, creditor_is_owed)

    return simplified
