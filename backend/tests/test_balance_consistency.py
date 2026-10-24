"""Tests for balance consistency and invariants."""
import uuid
from datetime import datetime

import pytest

from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.members.balance import recalculate


def _make_member(tenant_id: uuid.UUID, name: str) -> TenantMember:
    return TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name=name,
        balance=0,
        joined_at=datetime.now(),
    )


async def _add_closed_cash_out(
    db_session,
    *,
    tenant_id: uuid.UUID,
    paid_by: uuid.UUID,
    created_by: uuid.UUID,
    title: str,
    category: str,
    line_items: list[dict],
) -> CashOut:
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=created_by,
        paid_by=paid_by,
        title=title,
        category=category,
        total_amount=sum(item["amount"] for item in line_items),
        status="closed",
    )
    db_session.add(cash_out)
    await db_session.flush()

    for index, item in enumerate(line_items):
        line_item = CashOutLineItem(
            id=uuid.uuid4(),
            cash_out_id=cash_out.id,
            description=item["description"],
            quantity=1,
            unit_price=item["amount"],
            amount=item["amount"],
            sort_order=index,
        )
        db_session.add(line_item)
        await db_session.flush()

        for member_id, share_amount in item["shares"].items():
            db_session.add(
                CashOutLineSplit(
                    id=uuid.uuid4(),
                    cash_out_line_item_id=line_item.id,
                    member_id=member_id,
                    share_amount=share_amount,
                )
            )
            if member_id != paid_by:
                db_session.add(
                    Transfer(
                        id=uuid.uuid4(),
                        tenant_id=tenant_id,
                        cash_out_id=cash_out.id,
                        from_member_id=member_id,
                        to_member_id=paid_by,
                        amount=share_amount,
                        created_by=created_by,
                        status="pending",
                        settlement_method="bank_transfer",
                    )
                )

    await db_session.flush()
    return cash_out


@pytest.mark.asyncio
async def test_balance_zero_sum_after_cash_out(db_session):
    tenant_id = uuid.uuid4()
    m1 = _make_member(tenant_id, "M1")
    m2 = _make_member(tenant_id, "M2")
    m3 = _make_member(tenant_id, "M3")
    db_session.add_all([m1, m2, m3])
    await db_session.commit()

    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=m1.id,
        created_by=m1.id,
        title="Group expense",
        category="other",
        line_items=[
            {
                "description": "Group expense",
                "amount": 300_000,
                "shares": {m1.id: 100_000, m2.id: 100_000, m3.id: 100_000},
            }
        ],
    )
    await db_session.commit()

    for member in [m1, m2, m3]:
        await recalculate(db_session, member.id)
        await db_session.refresh(member)

    assert m1.balance == 200_000
    assert m2.balance == -100_000
    assert m3.balance == -100_000
    assert m1.balance + m2.balance + m3.balance == 0


@pytest.mark.asyncio
async def test_balance_after_multiple_operations(db_session):
    tenant_id = uuid.uuid4()
    m1 = _make_member(tenant_id, "M1")
    m2 = _make_member(tenant_id, "M2")
    m3 = _make_member(tenant_id, "M3")
    db_session.add_all([m1, m2, m3])
    await db_session.commit()

    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=m1.id,
        created_by=m1.id,
        title="CO1",
        category="booking",
        line_items=[
            {
                "description": "CO1",
                "amount": 300_000,
                "shares": {m1.id: 100_000, m2.id: 100_000, m3.id: 100_000},
            }
        ],
    )
    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=m2.id,
        created_by=m2.id,
        title="CO2",
        category="other",
        line_items=[
            {
                "description": "CO2",
                "amount": 150_000,
                "shares": {m2.id: 75_000, m3.id: 75_000},
            }
        ],
    )
    # Create topup transfer for m3 (instead of ManualPayment)
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=None,  # Topup
            to_member_id=m3.id,
            amount=100_000,
            source="cash",
            created_by=m3.id,
            status="completed",
            settlement_method="manual",
        )
    )
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=m1.id,
            to_member_id=m2.id,
            amount=50_000,
            created_by=m1.id,
            status="pending",
            settlement_method="bank_transfer",
        )
    )
    await db_session.commit()

    for member in [m1, m2, m3]:
        await recalculate(db_session, member.id)
        await db_session.refresh(member)

    assert m1.balance == 150_000
    assert m2.balance == 25_000
    assert m3.balance == -75_000
    assert m1.balance + m2.balance + m3.balance == 100_000


@pytest.mark.asyncio
async def test_balance_idempotent(db_session):
    tenant_id = uuid.uuid4()
    m1 = _make_member(tenant_id, "M1")
    m2 = _make_member(tenant_id, "M2")
    db_session.add_all([m1, m2])
    await db_session.commit()

    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=m1.id,
        created_by=m1.id,
        title="Test",
        category="other",
        line_items=[
            {
                "description": "Test",
                "amount": 200_000,
                "shares": {m1.id: 100_000, m2.id: 100_000},
            }
        ],
    )
    await db_session.commit()

    await recalculate(db_session, m1.id)
    await recalculate(db_session, m2.id)
    await db_session.refresh(m1)
    await db_session.refresh(m2)
    first = (m1.balance, m2.balance)

    await recalculate(db_session, m1.id)
    await recalculate(db_session, m2.id)
    await db_session.refresh(m1)
    await db_session.refresh(m2)
    assert (m1.balance, m2.balance) == first


@pytest.mark.asyncio
async def test_balance_cash_out_cancel_reverses(db_session):
    tenant_id = uuid.uuid4()
    m1 = _make_member(tenant_id, "M1")
    m2 = _make_member(tenant_id, "M2")
    db_session.add_all([m1, m2])
    await db_session.commit()

    cash_out = await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=m1.id,
        created_by=m1.id,
        title="Cancelable",
        category="other",
        line_items=[
            {
                "description": "Cancelable",
                "amount": 180_000,
                "shares": {m1.id: 90_000, m2.id: 90_000},
            }
        ],
    )
    await db_session.commit()

    await recalculate(db_session, m1.id)
    await recalculate(db_session, m2.id)
    await db_session.refresh(m1)
    await db_session.refresh(m2)
    assert m1.balance == 90_000
    assert m2.balance == -90_000

    await CashOutService(db_session).cancel(cash_out.id)

    await recalculate(db_session, m1.id)
    await recalculate(db_session, m2.id)
    await db_session.refresh(m1)
    await db_session.refresh(m2)
    assert m1.balance == 0
    assert m2.balance == 0


@pytest.mark.asyncio
async def test_balance_transfer_reverses_on_delete(db_session):
    tenant_id = uuid.uuid4()
    m1 = _make_member(tenant_id, "M1")
    m2 = _make_member(tenant_id, "M2")
    db_session.add_all([m1, m2])
    await db_session.commit()

    cash_out = await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=m1.id,
        created_by=m1.id,
        title="Setup",
        category="other",
        line_items=[
            {
                "description": "Setup",
                "amount": 100_000,
                "shares": {m1.id: 50_000, m2.id: 50_000},
            }
        ],
    )
    await db_session.commit()

    await recalculate(db_session, m1.id)
    await recalculate(db_session, m2.id)

    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=m1.id,
        to_member_id=m2.id,
        amount=30_000,
        created_by=m1.id,
        status="pending",
        settlement_method="bank_transfer",
    )
    db_session.add(transfer)
    await db_session.commit()

    await recalculate(db_session, m1.id)
    await recalculate(db_session, m2.id)
    await db_session.refresh(m1)
    await db_session.refresh(m2)
    assert m1.balance == 20_000
    assert m2.balance == -20_000

    await db_session.delete(transfer)
    await db_session.commit()

    await recalculate(db_session, m1.id)
    await recalculate(db_session, m2.id)
    await db_session.refresh(m1)
    await db_session.refresh(m2)
    assert m1.balance == 50_000
    assert m2.balance == -50_000
