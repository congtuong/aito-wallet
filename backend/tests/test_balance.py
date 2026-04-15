import uuid
from datetime import datetime

import pytest

from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from app.models.payment import Payment
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.services.members.balance import recalculate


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

    await db_session.flush()
    return cash_out


@pytest.mark.asyncio
async def test_recalculate_balance_from_payments(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="John",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)

    db_session.add(
        Payment(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            member_id=member_id,
            amount=500_000,
            source="cash",
            status="verified",
        )
    )
    await db_session.commit()

    new_balance = await recalculate(db_session, member_id)
    assert new_balance == 500_000


@pytest.mark.asyncio
async def test_recalculate_balance_includes_cash_outs_as_payer(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="John",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)

    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=member_id,
        created_by=member_id,
        title="Court booking",
        category="booking",
        line_items=[
            {
                "description": "Court booking",
                "amount": 300_000,
                "shares": {member_id: 100_000},
            }
        ],
    )
    await db_session.commit()

    new_balance = await recalculate(db_session, member_id)
    assert new_balance == 200_000


@pytest.mark.asyncio
async def test_recalculate_balance_includes_cash_outs_as_participant(db_session):
    tenant_id = uuid.uuid4()
    payer_id = uuid.uuid4()
    participant_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=payer_id,
                tenant_id=tenant_id,
                name="Payer",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=participant_id,
                tenant_id=tenant_id,
                name="Participant",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=payer_id,
        created_by=payer_id,
        title="Court booking",
        category="booking",
        line_items=[
            {
                "description": "Court booking",
                "amount": 300_000,
                "shares": {participant_id: 100_000},
            }
        ],
    )
    await db_session.commit()

    new_balance = await recalculate(db_session, participant_id)
    assert new_balance == -100_000


@pytest.mark.asyncio
async def test_recalculate_balance_includes_transfers(db_session):
    tenant_id = uuid.uuid4()
    member1_id = uuid.uuid4()
    member2_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=member1_id,
                tenant_id=tenant_id,
                name="Member1",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=member2_id,
                tenant_id=tenant_id,
                name="Member2",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=member1_id,
            to_member_id=member2_id,
            amount=100_000,
            created_by=member1_id,
        )
    )
    await db_session.commit()

    balance1 = await recalculate(db_session, member1_id)
    balance2 = await recalculate(db_session, member2_id)

    assert balance1 == 100_000
    assert balance2 == -100_000


@pytest.mark.asyncio
async def test_recalculate_balance_negative(db_session):
    tenant_id = uuid.uuid4()
    payer_id = uuid.uuid4()
    member_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=payer_id,
                tenant_id=tenant_id,
                name="Payer",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=member_id,
                tenant_id=tenant_id,
                name="John",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=payer_id,
        created_by=payer_id,
        title="Court booking",
        category="booking",
        line_items=[
            {
                "description": "Court booking",
                "amount": 300_000,
                "shares": {member_id: 100_000},
            }
        ],
    )
    await db_session.commit()

    new_balance = await recalculate(db_session, member_id)
    assert new_balance == -100_000


@pytest.mark.asyncio
async def test_recalculate_balance_full_example(db_session):
    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    other1_id = uuid.uuid4()
    other2_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=user_id,
                tenant_id=tenant_id,
                name="User",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=other1_id,
                tenant_id=tenant_id,
                name="Other1",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=other2_id,
                tenant_id=tenant_id,
                name="Other2",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    db_session.add(
        Payment(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            member_id=user_id,
            amount=500_000,
            source="cash",
            status="verified",
        )
    )
    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=user_id,
        created_by=user_id,
        title="Court booking",
        category="booking",
        line_items=[
            {
                "description": "Court booking",
                "amount": 300_000,
                "shares": {
                    user_id: 100_000,
                    other1_id: 100_000,
                    other2_id: 100_000,
                },
            }
        ],
    )
    await db_session.commit()

    new_balance = await recalculate(db_session, user_id)
    assert new_balance == 700_000
