"""The repository refuses drafts that must never reach the ledger.

single-line expense, multi-line expense, event conversion and recurring runs
all persist through ``CashOutRepo.create_with_line_items``; tool-level
validation cannot cover the last two, so the invariants live here.
"""

import json
import uuid
from unittest.mock import patch

import pytest
from sqlalchemy import func, select

from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem
from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from tests.conftest import make_db_override


async def _seed(db_session, invite_code: str):
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code=invite_code)
    db_session.add(tenant)
    await db_session.flush()
    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()
    return tenant, alice, bob


def _item(description: str = "Court", unit_price: int = 100000, **overrides) -> dict:
    item = {
        "description": description,
        "quantity": 1,
        "unit_price": unit_price,
        "participant_shares": {uuid.uuid4(): unit_price},
    }
    item.update(overrides)
    return item


async def _write(db_session, tenant, alice, line_items, discount_amount: int = 0):
    return await CashOutRepo(db_session).create_with_line_items(
        tenant_id=tenant.id,
        created_by=alice.id,
        paid_by=alice.id,
        title="Bill",
        category="booking",
        line_items_data=line_items,
        discount_amount=discount_amount,
    )


async def _assert_nothing_written(db_session) -> None:
    cash_outs = await db_session.execute(select(func.count()).select_from(CashOut))
    lines = await db_session.execute(select(func.count()).select_from(CashOutLineItem))
    assert cash_outs.scalar_one() == 0
    assert lines.scalar_one() == 0


@pytest.mark.asyncio
async def test_repo_refuses_zero_unit_price(db_session):
    tenant, alice, _bob = await _seed(db_session, "GATE10")

    with pytest.raises(ValueError, match="unit_price must be greater than 0"):
        await _write(db_session, tenant, alice, [_item(unit_price=0)])

    await _assert_nothing_written(db_session)


@pytest.mark.asyncio
async def test_repo_refuses_blank_description(db_session):
    tenant, alice, _bob = await _seed(db_session, "GATE11")

    with pytest.raises(ValueError, match="requires a description"):
        await _write(db_session, tenant, alice, [_item(description="   ")])

    await _assert_nothing_written(db_session)


@pytest.mark.asyncio
async def test_repo_refuses_amount_that_does_not_match_the_arithmetic(db_session):
    tenant, alice, _bob = await _seed(db_session, "GATE12")

    with pytest.raises(ValueError, match="does not match"):
        await _write(db_session, tenant, alice, [_item(amount=1000)])

    await _assert_nothing_written(db_session)


@pytest.mark.asyncio
async def test_repo_refuses_line_discount_above_subtotal(db_session):
    tenant, alice, _bob = await _seed(db_session, "GATE13")

    with pytest.raises(ValueError, match="cannot exceed subtotal"):
        await _write(db_session, tenant, alice, [_item(discount_amount=100001)])

    await _assert_nothing_written(db_session)


@pytest.mark.asyncio
async def test_repo_refuses_shares_above_the_line_amount(db_session):
    tenant, alice, _bob = await _seed(db_session, "GATE14")

    item = _item()
    item["participant_shares"] = {uuid.uuid4(): 100001}

    with pytest.raises(ValueError, match="more than the line amount"):
        await _write(db_session, tenant, alice, [item])

    await _assert_nothing_written(db_session)


@pytest.mark.asyncio
async def test_execute_recurring_refuses_a_template_with_a_zero_price_line(db_session):
    """The recurring route bypasses the expense tools; the repo still refuses."""
    from courtpay_mcp.main import execute_recurring
    from courtpay_mcp.models.recurring_cash_out import RecurringCashOut
    from courtpay_mcp.tenant_context import member_id_var, tenant_id_var

    tenant, alice, _bob = await _seed(db_session, "GATE15")
    recurring = RecurringCashOut(
        tenant_id=tenant.id,
        created_by=alice.id,
        paid_by=alice.id,
        title="Weekly court",
        category="booking",
        total_amount=0,
        discount_amount=0,
        line_items=json.dumps(
            [
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 0,
                    "split_type": "equal",
                    "participant_names": ["Alice", "Bob"],
                }
            ]
        ),
        cron_pattern="weekly:mon",
        is_active=True,
    )
    db_session.add(recurring)
    await db_session.flush()

    tenant_token = tenant_id_var.set(str(tenant.id))
    member_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await execute_recurring(recurring_id=str(recurring.id))
        assert result["success"] is False
        assert "unit_price must be greater than 0" in result["message"]
    finally:
        member_id_var.reset(member_token)
        tenant_id_var.reset(tenant_token)

    await _assert_nothing_written(db_session)
