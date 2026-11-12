"""Participant-list policy for expenses.

A participant list is the *identity* of who shares the bill, so each
person appears once. "Two slots" — someone brought a friend — is a split
weight, not a second name: the list says Alice once, a custom split says
she pays twice the share.

These tests pin both halves of that rule, at the dry-run (validate) and
the write (create) entry points.
"""

from __future__ import annotations

import pytest

from courtpay_mcp.tools.expense_tools import create_expense, validate_cash_out


async def _seed_three(db_session):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    charlie = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    db_session.add_all([alice, bob, charlie])
    await db_session.flush()
    return tenant


def _duplicate_errors(errors: list[str]) -> list[str]:
    return [error for error in errors if "more than once" in error]


@pytest.mark.asyncio
async def test_validate_rejects_a_repeated_participant(db_session):
    """A duplicated name must fail, not be silently collapsed to one share."""
    tenant = await _seed_three(db_session)

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        title="Court booking",
        total_amount=300000,
        participant_names=["Alice", "Alice", "Bob", "Charlie"],
    )

    assert result["ok"] is False
    assert _duplicate_errors(result["errors"]), result["errors"]
    assert "custom" in " ".join(result["errors"]).lower()
    assert result["missing_members"] == []


@pytest.mark.asyncio
async def test_validate_accepts_two_slots_as_a_custom_split(db_session):
    """The supported way to charge someone twice: custom amounts."""
    tenant = await _seed_three(db_session)

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="custom",
        title="Court booking",
        total_amount=400000,
        participant_names=["Alice", "Bob", "Charlie"],
        custom_splits={"Alice": 200000, "Bob": 100000, "Charlie": 100000},
    )

    assert result["ok"] is True
    assert result["errors"] == []


@pytest.mark.asyncio
async def test_validate_rejects_custom_splits_on_an_equal_split(db_session):
    """Amounts on an equal split are silently ignored today; make it loud."""
    tenant = await _seed_three(db_session)

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        title="Court booking",
        total_amount=400000,
        participant_names=["Alice", "Bob", "Charlie"],
        custom_splits={"Alice": 200000, "Bob": 100000, "Charlie": 100000},
    )

    assert result["ok"] is False
    assert any("equal" in error.lower() for error in result["errors"])


@pytest.mark.asyncio
async def test_validate_rejects_a_repeated_line_item_participant(db_session):
    """The same rule holds inside a multi-line bill."""
    tenant = await _seed_three(db_session)

    result = await validate_cash_out(
        db_session,
        str(tenant.id),
        created_by_name="Alice",
        paid_by_name="Alice",
        category="booking",
        split_type="equal",
        line_items=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 300000,
                "participant_names": ["Alice", "Alice", "Bob"],
            }
        ],
    )

    assert result["ok"] is False
    assert _duplicate_errors(result["errors"]), result["errors"]


@pytest.mark.asyncio
async def test_create_rejects_a_repeated_participant(db_session):
    """The write path refuses the list too, before it can mis-split money."""
    tenant = await _seed_three(db_session)

    with pytest.raises(ValueError, match="more than once"):
        await create_expense(
            db_session,
            str(tenant.id),
            "Alice",
            "Alice",
            "Court booking",
            "booking",
            300000,
            "equal",
            ["Alice", "Alice", "Bob", "Charlie"],
        )


@pytest.mark.asyncio
async def test_create_charges_two_slots_through_a_custom_split(db_session):
    """Two slots stay possible: Alice pays 200k of a 400k bill."""
    tenant = await _seed_three(db_session)

    result = await create_expense(
        db_session,
        str(tenant.id),
        "Alice",
        "Alice",
        "Court booking",
        "booking",
        400000,
        "custom",
        ["Alice", "Bob", "Charlie"],
        custom_splits={"Alice": 200000, "Bob": 100000, "Charlie": 100000},
    )

    assert result["success"] is True
    shares = {share["name"]: share["amount"] for share in result["data"]["shares"]}
    assert shares == {"Alice": 200000, "Bob": 100000, "Charlie": 100000}


@pytest.mark.asyncio
async def test_create_rejects_a_negative_custom_share(db_session):
    """Custom amounts are money owed: a negative share would mint value."""
    tenant = await _seed_three(db_session)

    with pytest.raises(ValueError, match="cannot be negative"):
        await create_expense(
            db_session,
            str(tenant.id),
            "Alice",
            "Alice",
            "Court",
            "booking",
            100000,
            "custom",
            ["Alice", "Bob"],
            custom_splits={"Alice": 150000, "Bob": -50000},
        )


@pytest.mark.asyncio
async def test_create_rejects_a_negative_percentage(db_session):
    """Percentages cannot go below zero even when the total adds up to 100."""
    tenant = await _seed_three(db_session)

    with pytest.raises(ValueError, match="cannot be negative"):
        await create_expense(
            db_session,
            str(tenant.id),
            "Alice",
            "Alice",
            "Court",
            "booking",
            100000,
            "percentage",
            ["Alice", "Bob"],
            custom_splits={"Alice": 150, "Bob": -50},
        )
