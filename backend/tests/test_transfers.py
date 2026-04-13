import uuid
from datetime import datetime

import pytest

from app.models.payment import Payment
from app.models.cash_out import CashOut, CashOutParticipant
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.services.transfers.service import TransferService


@pytest.mark.asyncio
async def test_create_transfer_updates_balances(db_session):
    """Creating a transfer should update both members' balances."""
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
    db_session.add_all([from_member, to_member, creator])

    # Set up initial balances using verified payment
    payment = Payment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        member_id=from_member_id,
        amount=100_000,
        source="cash",
        status="verified",
    )
    db_session.add(payment)

    # Set up initial negative balance for to_member using cash out
    payer_id = uuid.uuid4()
    payer = TenantMember(
        id=payer_id,
        tenant_id=tenant_id,
        name="Payer",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(payer)

    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=payer_id,
        paid_by=payer_id,
        title="Initial expense",
        category="other",
        total_amount=50_000,
        split_type="equal",
        status="closed",
    )
    db_session.add(cash_out)

    cop = CashOutParticipant(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        member_id=to_member_id,
        share_amount=50_000,
    )
    db_session.add(cop)
    await db_session.commit()

    # Initial balances: from_member=100k, to_member=-50k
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

    assert transfer.amount == 50_000
    assert transfer.from_member_id == from_member_id
    assert transfer.to_member_id == to_member_id

    # Balances should be updated
    await db_session.refresh(from_member)
    await db_session.refresh(to_member)
    assert from_member.balance == 150_000  # 100k + 50k sent
    assert to_member.balance == -100_000  # -50k - 50k received


@pytest.mark.asyncio
async def test_create_transfer_same_person_raises(db_session):
    """Cannot create a transfer to oneself."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()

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
            from_id=member_id,
            to_id=member_id,
            amount=50_000,
            created_by=member_id,
        )


@pytest.mark.asyncio
async def test_delete_transfer_reverses_balances(db_session):
    """Deleting a transfer should reverse the balance changes."""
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
    db_session.add_all([from_member, to_member, creator])

    # Set up initial balances using verified payment
    payment = Payment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        member_id=from_member_id,
        amount=100_000,
        source="cash",
        status="verified",
    )
    db_session.add(payment)

    # Set up initial negative balance for to_member using cash out
    payer_id = uuid.uuid4()
    payer = TenantMember(
        id=payer_id,
        tenant_id=tenant_id,
        name="Payer",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(payer)

    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=payer_id,
        paid_by=payer_id,
        title="Initial expense",
        category="other",
        total_amount=50_000,
        split_type="equal",
        status="closed",
    )
    db_session.add(cash_out)

    cop = CashOutParticipant(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        member_id=to_member_id,
        share_amount=50_000,
    )
    db_session.add(cop)
    await db_session.commit()

    # Initial balances: from_member=100k, to_member=-50k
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

    # Verify balances after transfer
    await db_session.refresh(from_member)
    await db_session.refresh(to_member)
    assert from_member.balance == 150_000
    assert to_member.balance == -100_000

    # Delete transfer
    await service.delete(transfer.id)

    # Balances should be reversed
    await db_session.refresh(from_member)
    await db_session.refresh(to_member)
    assert from_member.balance == 100_000  # Back to original
    assert to_member.balance == -50_000  # Back to original
