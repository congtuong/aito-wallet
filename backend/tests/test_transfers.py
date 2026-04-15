import uuid
from datetime import datetime

import pytest

from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from app.models.payment import Payment
from app.models.tenant_member import TenantMember
from app.services.transfers.service import TransferService


async def _add_closed_cash_out(
    db_session,
    *,
    tenant_id: uuid.UUID,
    paid_by: uuid.UUID,
    created_by: uuid.UUID,
    amount: int,
    participant_id: uuid.UUID,
) -> None:
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=created_by,
        paid_by=paid_by,
        title="Initial expense",
        category="other",
        total_amount=amount,
        status="closed",
    )
    db_session.add(cash_out)
    await db_session.flush()

    line_item = CashOutLineItem(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        description="Initial expense",
        quantity=1,
        unit_price=amount,
        amount=amount,
        sort_order=0,
    )
    db_session.add(line_item)
    await db_session.flush()
    db_session.add(
        CashOutLineSplit(
            id=uuid.uuid4(),
            cash_out_line_item_id=line_item.id,
            member_id=participant_id,
            share_amount=amount,
        )
    )


@pytest.mark.asyncio
async def test_create_transfer_updates_balances(db_session):
    tenant_id = uuid.uuid4()
    from_member_id = uuid.uuid4()
    to_member_id = uuid.uuid4()
    created_by = uuid.uuid4()

    from_member = TenantMember(
        id=from_member_id,
        tenant_id=tenant_id,
        name="From",
        balance=0,
        joined_at=datetime.now(),
    )
    to_member = TenantMember(
        id=to_member_id,
        tenant_id=tenant_id,
        name="To",
        balance=0,
        joined_at=datetime.now(),
    )
    creator = TenantMember(
        id=created_by,
        tenant_id=tenant_id,
        name="Creator",
        balance=0,
        joined_at=datetime.now(),
    )
    payer = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Payer",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([from_member, to_member, creator, payer])

    db_session.add(
        Payment(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            member_id=from_member_id,
            amount=100_000,
            source="cash",
            status="verified",
        )
    )
    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=payer.id,
        created_by=payer.id,
        amount=50_000,
        participant_id=to_member_id,
    )
    await db_session.commit()

    from_member.balance = 100_000
    to_member.balance = -50_000
    await db_session.commit()

    transfer = await TransferService(db_session).create(
        tenant_id=tenant_id,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=50_000,
        description="Test transfer",
        created_by=created_by,
    )

    assert transfer.amount == 50_000
    await db_session.refresh(from_member)
    await db_session.refresh(to_member)
    assert from_member.balance == 150_000
    assert to_member.balance == -100_000


@pytest.mark.asyncio
async def test_create_transfer_same_person_raises(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

    db_session.add(
        TenantMember(
            id=member_id,
            tenant_id=tenant_id,
            name="Member",
            balance=0,
            joined_at=datetime.now(),
        )
    )
    await db_session.commit()

    with pytest.raises(ValueError, match="Cannot transfer to oneself"):
        await TransferService(db_session).create(
            tenant_id=tenant_id,
            from_id=member_id,
            to_id=member_id,
            amount=50_000,
            created_by=member_id,
        )


@pytest.mark.asyncio
async def test_delete_transfer_reverses_balances(db_session):
    tenant_id = uuid.uuid4()
    from_member_id = uuid.uuid4()
    to_member_id = uuid.uuid4()
    created_by = uuid.uuid4()

    from_member = TenantMember(
        id=from_member_id,
        tenant_id=tenant_id,
        name="From",
        balance=0,
        joined_at=datetime.now(),
    )
    to_member = TenantMember(
        id=to_member_id,
        tenant_id=tenant_id,
        name="To",
        balance=0,
        joined_at=datetime.now(),
    )
    creator = TenantMember(
        id=created_by,
        tenant_id=tenant_id,
        name="Creator",
        balance=0,
        joined_at=datetime.now(),
    )
    payer = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Payer",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([from_member, to_member, creator, payer])

    db_session.add(
        Payment(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            member_id=from_member_id,
            amount=100_000,
            source="cash",
            status="verified",
        )
    )
    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=payer.id,
        created_by=payer.id,
        amount=50_000,
        participant_id=to_member_id,
    )
    await db_session.commit()

    from_member.balance = 100_000
    to_member.balance = -50_000
    await db_session.commit()

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=50_000,
        description="Test transfer",
        created_by=created_by,
    )

    await db_session.refresh(from_member)
    await db_session.refresh(to_member)
    assert from_member.balance == 150_000
    assert to_member.balance == -100_000

    await service.delete(transfer.id)

    await db_session.refresh(from_member)
    await db_session.refresh(to_member)
    assert from_member.balance == 100_000
    assert to_member.balance == -50_000
