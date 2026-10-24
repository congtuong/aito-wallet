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
    net_balances = _calculate_net_balances(debts)
    debtors = _collect_debtors(net_balances)
    creditors = _collect_creditors(net_balances)
    return _match_debtors_to_creditors(debtors, creditors)


def _calculate_net_balances(debts: list[Debt]) -> dict[uuid.UUID, int]:
    """Net balance per member (total owed - total owed to them)."""
    net_balances: dict[uuid.UUID, int] = defaultdict(int)

    for debt in debts:
        if debt["amount"] <= 0:
            continue  # Skip zero or negative amounts

        # debtor owes money (negative)
        net_balances[debt["from_member_id"]] -= debt["amount"]
        # creditor is owed money (positive)
        net_balances[debt["to_member_id"]] += debt["amount"]

    return net_balances


def _collect_debtors(
    net_balances: dict[uuid.UUID, int],
) -> list[tuple[uuid.UUID, int]]:
    """Members with a negative net balance — they owe money."""
    return [
        (member_id, -balance)
        for member_id, balance in net_balances.items()
        if balance < 0
    ]


def _collect_creditors(
    net_balances: dict[uuid.UUID, int],
) -> list[tuple[uuid.UUID, int]]:
    """Members with a positive net balance — they are owed money."""
    return [
        (member_id, balance)
        for member_id, balance in net_balances.items()
        if balance > 0
    ]


def _match_debtors_to_creditors(
    debtors: list[tuple[uuid.UUID, int]],
    creditors: list[tuple[uuid.UUID, int]],
) -> list[dict[str, uuid.UUID | int]]:
    """Match debtors to creditors to minimize the number of transfers."""
    simplified: list[dict[str, uuid.UUID | int]] = []

    i = 0  # debtor index
    j = 0  # creditor index

    while i < len(debtors) and j < len(creditors):
        i, j = _settle_pair(debtors, creditors, i, j, simplified)

    return simplified


def _settle_pair(
    debtors: list[tuple[uuid.UUID, int]],
    creditors: list[tuple[uuid.UUID, int]],
    i: int,
    j: int,
    simplified: list[dict[str, uuid.UUID | int]],
) -> tuple[int, int]:
    """Settle one debtor against one creditor, returning the next indices."""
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

    return i, j
