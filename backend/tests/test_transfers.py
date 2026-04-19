import uuid
from datetime import datetime
import pytest
from app.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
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
    await db_session.flush()

    # Create pending settlement transfer for   cash out
    # participant owes paid_by
    if participant_id != paid_by:
        settlement_transfer = Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            cash_out_id=cash_out.id,
            from_member_id=participant_id,
            to_member_id=paid_by,
            amount=amount,
            description=f"Settlement for {cash_out.title}",
            created_by=created_by,
            status="pending",
            settlement_method="manual",
        )
        db_session.add(settlement_transfer)
        await db_session.flush()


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
    payer = TenantMember(
        id=created_by,
        tenant_id=tenant_id,
        name="Payer",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([from_member, to_member, payer])
    await db_session.commit()

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=50_000,
        created_by=created_by,
        status="pending",
    )
    await db_session.refresh(from_member)
    await db_session.refresh(to_member)
    await db_session.refresh(payer)

    # from_member: topups(0) + received(0) - sent(50k) = -50k
    # to_member: topups(0) + received(50k) - sent(0) = 50k
    # payer: topups(0) + received(0) - sent(0) = 0
    assert from_member.balance == -50_000
    assert to_member.balance == 50_000
    assert payer.balance == 0
    assert transfer.amount == 50_000
    assert transfer.status == "pending"


@pytest.mark.asyncio
async def test_create_transfer_same_person_raises(db_session):
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    created_by = uuid.uuid4()
    member = TenantMember(
        id=member_id,
        tenant_id=tenant_id,
        name="Member",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(member)
    await db_session.commit()

    service = TransferService(db_session)
    with pytest.raises(ValueError, match="Cannot transfer to oneself"):
        await service.create(
            tenant_id=tenant_id,
            cash_out_id=None,
            from_id=member_id,
            to_id=member_id,
            amount=50_000,
            created_by=created_by,
            status="pending",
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
    payer = TenantMember(
        id=created_by,
        tenant_id=tenant_id,
        name="Payer",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([from_member, to_member, payer])
    await db_session.commit()

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=50_000,
        created_by=created_by,
        status="pending",
    )
    await db_session.refresh(from_member)
    await db_session.refresh(to_member)
    await db_session.refresh(payer)

    # from_member: topups(0) + received(0) - sent(50k) = -50k
    # to_member: topups(0) + received(50k) - sent(0) = 50k
    # payer: topups(0) + received(0) - sent(0) = 0
    assert from_member.balance == -50_000
    assert to_member.balance == 50_000
    assert payer.balance == 0
    assert transfer.amount == 50_000

    await service.delete(transfer.id)
    await db_session.refresh(from_member)
    await db_session.refresh(to_member)
    await db_session.refresh(payer)

    # After deletion, from_member has 0 topup + 0 received - 0 sent = 0
    # to_member has 0 topup + 0 received - 0 sent = 0
    # payer has 0
    # Note: With Transfer-only model, balances are calculated from transfers only.
    # Initial balances in this test are all zero, so result is correct.
    assert from_member.balance == 0
    assert to_member.balance == 0
    assert payer.balance == 0


@pytest.mark.asyncio
async def test_list_transfers(db_session):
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
    db_session.add_all([from_member, to_member])
    await db_session.commit()

    service = TransferService(db_session)

    # Completed transfer
    await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=50_000,
        created_by=created_by,
        status="completed",
    )

    # Pending transfer
    await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=30_000,
        created_by=created_by,
        status="pending",
    )

    transfers = await service.list(tenant_id)
    assert len(transfers) == 2
    assert transfers[0].amount == 50_000
    assert transfers[0].status == "completed"
    assert transfers[1].amount == 30_000
    assert transfers[1].status == "pending"

    # After deletion, from_member has 0 topup + 0 received - 0 sent = 0
    # to_member has 0 topup + 0 received - 0 sent = 0
    # payer has 0
    # Note: With Transfer-only model, balances are calculated from transfers only.
    # Initial balances in this test are all zero, so result is correct.
    assert from_member.balance == 0
    assert to_member.balance == 0
    assert payer.balance == 0


@pytest.mark.asyncio
async def test_list_transfers(db_session):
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
    db_session.add_all([from_member, to_member])
    await db_session.commit()

    service = TransferService(db_session)

    # Completed transfer
    await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=50_000,
        created_by=created_by,
        status="completed",
    )

    # Pending transfer
    await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=30_000,
        created_by=created_by,
        status="pending",
    )

    transfers = await service.list(tenant_id)
    assert len(transfers) == 2
    assert transfers[0].amount == 50_000
    assert transfers[0].status == "completed"
    assert transfers[1].amount == 30_000
    assert transfers[1].status == "pending"
