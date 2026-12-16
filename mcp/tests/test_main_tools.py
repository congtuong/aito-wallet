"""Tests for public MCP cash-out validation tools."""

import json
import uuid
from contextlib import asynccontextmanager
from unittest.mock import patch

import pytest
from sqlalchemy import select

from courtpay_mcp.tenant_context import tenant_id_var
from tests.conftest import make_db_override


@pytest.mark.asyncio
async def test_validate_cash_out_public_tool_returns_structured_result(db_session):
    from courtpay_mcp.main import validate_cash_out
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST123")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    token = tenant_id_var.set(str(tenant.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await validate_cash_out(
                created_by_name="Alice",
                paid_by_name="Alice",
                category="booking",
                split_type="equal",
                participant_names=["Alice", "Bob", "Gina"],
                line_items=[
                    {
                        "description": "Court",
                        "quantity": 1,
                        "unit_price": 180000,
                        "participant_names": ["Alice", "Bob", "Gina"],
                    }
                ],
            )
    finally:
        tenant_id_var.reset(token)

    assert result["ok"] is False
    assert result["missing_members"] == ["Gina"]
    assert result["computed_total"] == 180000


@pytest.mark.asyncio
async def test_create_recurring_public_tool_supports_discount_amount(db_session):
    from courtpay_mcp.main import create_recurring
    from courtpay_mcp.models.recurring_cash_out import RecurringCashOut
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST124")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    token = tenant_id_var.set(str(tenant.id))
    from courtpay_mcp.tenant_context import member_id_var

    m_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await create_recurring(
                created_by_name="Alice",
                paid_by_name="Alice",
                title="Weekly court",
                category="booking",
                total_amount=120000,
                cron_pattern="weekly:mon",
                participant_names=["Alice", "Bob"],
                discount_amount=10000,
            )
    finally:
        member_id_var.reset(m_token)
        tenant_id_var.reset(token)

    assert result["success"] is True
    assert result["data"]["discount_amount"] == 10000

    recurring = (
        await db_session.execute(
            select(RecurringCashOut).where(
                RecurringCashOut.id == uuid.UUID(result["data"]["id"])
            )
        )
    ).scalar_one()
    assert recurring.discount_amount == 10000
    assert json.loads(recurring.line_items)[0]["unit_price"] == 130000


@pytest.mark.asyncio
async def test_create_recurring_public_tool_rejects_discount_above_total(db_session):
    from courtpay_mcp.main import create_recurring
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST127")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    db_session.add(alice)
    await db_session.flush()

    token = tenant_id_var.set(str(tenant.id))
    from courtpay_mcp.tenant_context import member_id_var

    m_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await create_recurring(
                created_by_name="Alice",
                paid_by_name="Alice",
                title="Weekly court",
                category="booking",
                total_amount=120000,
                cron_pattern="weekly:mon",
                discount_amount=130000,
            )
        assert result["success"] is False
        assert "discount_amount cannot exceed total_amount" in result["message"]
    finally:
        member_id_var.reset(m_token)
        tenant_id_var.reset(token)


@pytest.mark.asyncio
async def test_execute_recurring_public_tool_applies_discounts_once(db_session):
    from courtpay_mcp.main import execute_recurring
    from courtpay_mcp.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
    from courtpay_mcp.models.recurring_cash_out import RecurringCashOut
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST125")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    recurring = RecurringCashOut(
        tenant_id=tenant.id,
        created_by=alice.id,
        paid_by=alice.id,
        title="Weekly court",
        category="booking",
        total_amount=100000,
        discount_amount=10000,
        line_items=json.dumps(
            [
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 120000,
                    "discount_amount": 20000,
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

    token = tenant_id_var.set(str(tenant.id))
    from courtpay_mcp.tenant_context import member_id_var

    m_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await execute_recurring(recurring_id=str(recurring.id))
    finally:
        member_id_var.reset(m_token)
        tenant_id_var.reset(token)

    assert result["success"] is True
    assert result["data"]["total_amount"] == 90000

    cash_out = (
        await db_session.execute(
            select(CashOut).where(
                CashOut.id == uuid.UUID(result["data"]["cash_out_id"])
            )
        )
    ).scalar_one()
    assert cash_out.total_amount == 90000
    assert cash_out.discount_amount == 10000

    line_item = (
        await db_session.execute(
            select(CashOutLineItem).where(CashOutLineItem.cash_out_id == cash_out.id)
        )
    ).scalar_one()
    assert line_item.amount == 100000
    assert line_item.discount_amount == 20000

    splits = list(
        (
            await db_session.execute(
                select(CashOutLineSplit).where(
                    CashOutLineSplit.cash_out_line_item_id == line_item.id
                )
            )
        ).scalars()
    )
    assert sum(split.share_amount for split in splits) == 90000
    assert sorted(split.share_amount for split in splits) == [45000, 45000]


@pytest.mark.asyncio
async def test_execute_recurring_public_tool_round_trips_default_discount_template(
    db_session,
):
    from courtpay_mcp.main import create_recurring, execute_recurring
    from courtpay_mcp.models.cash_out import CashOut
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember

    tenant = Tenant(name="Test Court", invite_code="TEST126")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    token = tenant_id_var.set(str(tenant.id))
    from courtpay_mcp.tenant_context import member_id_var

    m_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            created = await create_recurring(
                created_by_name="Alice",
                paid_by_name="Alice",
                title="Weekly court",
                category="booking",
                total_amount=120000,
                cron_pattern="weekly:mon",
                participant_names=["Alice", "Bob"],
                discount_amount=10000,
            )
            executed = await execute_recurring(recurring_id=created["data"]["id"])
    finally:
        member_id_var.reset(m_token)
        tenant_id_var.reset(token)

    assert created["success"] is True
    assert executed["success"] is True
    assert executed["data"]["total_amount"] == 120000

    cash_out = (
        await db_session.execute(
            select(CashOut).where(
                CashOut.id == uuid.UUID(executed["data"]["cash_out_id"])
            )
        )
    ).scalar_one()
    assert cash_out.total_amount == 120000
    assert cash_out.discount_amount == 10000


@pytest.mark.asyncio
async def test_create_transfer_via_mcp_tool(db_session):
    from courtpay_mcp.main import create_transfer
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.tenant_context import member_id_var

    tenant = Tenant(name="Test Court", invite_code="TEST999")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    db_session.add_all([alice, bob])
    await db_session.flush()

    # Give Alice some money
    db_session.add(
        Transfer(
            tenant_id=tenant.id,
            from_member_id=None,
            to_member_id=alice.id,
            amount=100000,
            status="completed",
            source="manual",
            created_by=alice.id,
        )
    )
    await db_session.flush()

    from courtpay_mcp.services.balance import recalculate

    await recalculate(db_session, alice.id)

    tenant_token = tenant_id_var.set(str(tenant.id))

    # 1. Test unauthorized caller (Bob trying to transfer money from Alice)
    member_token = member_id_var.set(str(bob.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await create_transfer(
                from_name="Alice",
                to_name="Bob",
                amount=40000,
                description="Lend",
            )
        assert result["success"] is False
        assert "Access denied: only the sender or admins" in result["message"]
    finally:
        member_id_var.reset(member_token)

    # 2. Test authorized caller (Alice transferring money from Alice)
    member_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await create_transfer(
                from_name="Alice",
                to_name="Bob",
                amount=40000,
                description="Lend",
            )
    finally:
        member_id_var.reset(member_token)
        tenant_id_var.reset(tenant_token)

    assert result["success"] is True
    assert result["data"]["amount"] == 40000
    assert result["data"]["from_name"] == "Alice"
    assert result["data"]["to_name"] == "Bob"


@pytest.mark.asyncio
async def test_update_transfer_via_mcp_tool(db_session):
    from courtpay_mcp.main import update_transfer
    from courtpay_mcp.models.tenant import Tenant
    from courtpay_mcp.models.tenant_member import TenantMember
    from courtpay_mcp.models.transfer import Transfer
    from courtpay_mcp.tenant_context import member_id_var

    tenant = Tenant(name="Test Court", invite_code="TEST777")
    db_session.add(tenant)
    await db_session.flush()

    alice = TenantMember(tenant_id=tenant.id, name="Alice", balance=0)
    bob = TenantMember(tenant_id=tenant.id, name="Bob", balance=0)
    charlie = TenantMember(tenant_id=tenant.id, name="Charlie", balance=0)
    dana = TenantMember(tenant_id=tenant.id, name="Dana", role="owner", balance=0)
    db_session.add_all([alice, bob, charlie, dana])
    await db_session.flush()

    # Create a manual transfer from Alice to Bob
    t = Transfer(
        tenant_id=tenant.id,
        from_member_id=alice.id,
        to_member_id=bob.id,
        amount=10000,
        status="pending",
        source="manual",
        created_by=alice.id,
    )
    db_session.add(t)
    await db_session.flush()

    tenant_token = tenant_id_var.set(str(tenant.id))

    # 1. Test unauthorized caller (Charlie, an unrelated member, trying to update)
    member_token = member_id_var.set(str(charlie.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await update_transfer(
                transfer_id=str(t.id),
                amount=15000,
                status="completed",
            )
        assert result["success"] is False
        assert "only the sender, receiver, or admins/owners" in result["message"]
    finally:
        member_id_var.reset(member_token)

    # 2. The debtor may edit the description, but not the amount or the status.
    member_token = member_id_var.set(str(alice.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await update_transfer(
                transfer_id=str(t.id),
                description="Updated lend",
            )
            assert result["success"] is True
            assert result["data"]["description"] == "Updated lend"

            change_result = await update_transfer(transfer_id=str(t.id), amount=15000)
            assert change_result["success"] is False
            assert "only admins/owners can change" in change_result["message"]

            approve_result = await update_transfer(
                transfer_id=str(t.id), status="completed"
            )
            assert approve_result["success"] is False
            assert "only the receiver can approve" in approve_result["message"]
    finally:
        member_id_var.reset(member_token)

    # 3. An owner may change the amount and force the settlement.
    member_token = member_id_var.set(str(dana.id))
    try:
        with patch("courtpay_mcp.main.get_db", make_db_override(db_session)):
            result = await update_transfer(
                transfer_id=str(t.id),
                amount=15000,
                status="completed",
            )
    finally:
        member_id_var.reset(member_token)
        tenant_id_var.reset(tenant_token)

    assert result["success"] is True
    assert result["data"]["amount"] == 15000
    assert result["data"]["status"] == "completed"
    assert result["data"]["description"] == "Updated lend"
    assert result["data"]["status"] == "completed"

    # Confirm database state was updated
    await db_session.refresh(t)
    assert t.amount == 15000
    assert t.status == "completed"
