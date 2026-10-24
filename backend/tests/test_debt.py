"""RED tests for debt simplification algorithm.

These tests should FAIL initially because the implementation doesn't exist yet.
After implementation, they should all pass.
"""

import uuid
import pytest

from courtpay.services.reporting.debt import simplify_debts


@pytest.mark.unit
def test_simplify_no_debts():
    """All zero balances → empty list."""
    debts = [
        {"from_member_id": uuid.uuid4(), "to_member_id": uuid.uuid4(), "amount": 0}
    ]
    result = simplify_debts(debts)
    assert result == []


@pytest.mark.unit
def test_simplify_simple_chain():
    """A owes B 50k, B owes C 50k → A owes C 50k (B is removed from chain)."""
    member_a = uuid.uuid4()
    member_b = uuid.uuid4()
    member_c = uuid.uuid4()

    debts = [
        {"from_member_id": member_a, "to_member_id": member_b, "amount": 50000},
        {"from_member_id": member_b, "to_member_id": member_c, "amount": 50000},
    ]
    result = simplify_debts(debts)

    # B should be removed from the transaction chain
    assert len(result) == 1
    assert result[0]["from_member_id"] == member_a
    assert result[0]["to_member_id"] == member_c
    assert result[0]["amount"] == 50000


@pytest.mark.unit
def test_simplify_complex():
    """Multiple relationships simplified: A→B 30k, B→C 20k, B→D 10k."""
    member_a = uuid.uuid4()
    member_b = uuid.uuid4()
    member_c = uuid.uuid4()
    member_d = uuid.uuid4()

    debts = [
        {"from_member_id": member_a, "to_member_id": member_b, "amount": 30000},
        {"from_member_id": member_b, "to_member_id": member_c, "amount": 20000},
        {"from_member_id": member_b, "to_member_id": member_d, "amount": 10000},
    ]
    result = simplify_debts(debts)

    # A owes C 20k and D 10k (B is removed)
    assert len(result) == 2

    # Check that all debts are from A
    for debt in result:
        assert debt["from_member_id"] == member_a

    # Check that the amounts are correct (order doesn't matter)
    amounts = sorted([debt["amount"] for debt in result])
    assert amounts == [10000, 20000]

    # Check that the creditors are C and D
    creditors = {debt["to_member_id"] for debt in result}
    assert creditors == {member_c, member_d}


@pytest.mark.unit
def test_simplify_settled():
    """All balanced → no transactions."""
    member_a = uuid.uuid4()
    member_b = uuid.uuid4()

    # A owes B 50k, B owes A 50k → they cancel out
    debts = [
        {"from_member_id": member_a, "to_member_id": member_b, "amount": 50000},
        {"from_member_id": member_b, "to_member_id": member_a, "amount": 50000},
    ]
    result = simplify_debts(debts)
    assert result == []


@pytest.mark.unit
def test_simplify_partial_offset():
    """A owes B 30k, B owes A 20k → A owes B 10k."""
    member_a = uuid.uuid4()
    member_b = uuid.uuid4()

    debts = [
        {"from_member_id": member_a, "to_member_id": member_b, "amount": 30000},
        {"from_member_id": member_b, "to_member_id": member_a, "amount": 20000},
    ]
    result = simplify_debts(debts)

    assert len(result) == 1
    assert result[0]["from_member_id"] == member_a
    assert result[0]["to_member_id"] == member_b
    assert result[0]["amount"] == 10000


@pytest.mark.unit
def test_simplify_multiple_parties():
    """Complex web: A owes B 40k, A owes C 30k, B owes C 20k, C owes A 10k."""
    member_a = uuid.uuid4()
    member_b = uuid.uuid4()
    member_c = uuid.uuid4()

    debts = [
        {"from_member_id": member_a, "to_member_id": member_b, "amount": 40000},
        {"from_member_id": member_a, "to_member_id": member_c, "amount": 30000},
        {"from_member_id": member_b, "to_member_id": member_c, "amount": 20000},
        {"from_member_id": member_c, "to_member_id": member_a, "amount": 10000},
    ]
    result = simplify_debts(debts)

    # Net result should be simplified
    # A: owes B 40k + owes C 30k + receives 10k from C = owes B 40k + owes C 20k
    # B: owes C 20k + receives 40k from A = receives 20k from A, owes C 20k
    # After simplification: A owes B 20k, A owes C 20k, B owes C 20k
    assert len(result) >= 1

    # Verify no zero amounts
    for debt in result:
        assert debt["amount"] > 0
