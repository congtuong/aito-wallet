import uuid
from datetime import datetime

import pytest
from sqlalchemy import select

from app.models.cash_out import CashOut, CashOutParticipant
from app.models.payment import Payment
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.services.members.balance import recalculate


@pytest.mark.asyncio
async def test_recalculate_balance_from_payments(db_session):
    """Balance should sum of verified payments."""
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

    payment = Payment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        member_id=member_id,
        amount=500_000,
        source="cash",
        status="verified",
    )
    db_session.add(payment)
    await db_session.commit()

    new_balance = await recalculate(db_session, member_id)
    assert new_balance == 500_000

    # Verify balance was updated
    await db_session.refresh(member)
    assert member.balance == 500_000


@pytest.mark.asyncio
async def test_recalculate_balance_includes_cash_outs_as_payer(db_session):
    """When member pays for a cash out, they get credit (total - their_share)."""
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

    # Closed cash out where John paid 300k, his share was 100k, so he gets +200k credit
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=member_id,
        paid_by=member_id,
        title="Court booking",
        category="booking",
        total_amount=300_000,
        split_type="equal",
        status="closed",
    )
    db_session.add(cash_out)

    participant = CashOutParticipant(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        member_id=member_id,
        share_amount=100_000,
    )
    db_session.add(participant)
    await db_session.commit()

    new_balance = await recalculate(db_session, member_id)
    assert new_balance == 200_000  # 300k paid - 100k share


@pytest.mark.asyncio
async def test_recalculate_balance_includes_cash_outs_as_participant(db_session):
    """When member participates but doesn't pay, their share is deducted."""
    tenant_id = uuid.uuid4()
    payer_id = uuid.uuid4()
    participant_id = uuid.uuid4()

    payer = TenantMember(
        id=payer_id,
        tenant_id=tenant_id,
        name="Payer",
        balance=0,
        joined_at=datetime.now(),
    )
    participant = TenantMember(
        id=participant_id,
        tenant_id=tenant_id,
        name="Participant",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([payer, participant])

    # Cash out paid by payer, participant owes 100k
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=payer_id,
        paid_by=payer_id,
        title="Court booking",
        category="booking",
        total_amount=300_000,
        split_type="equal",
        status="closed",
    )
    db_session.add(cash_out)

    cop = CashOutParticipant(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        member_id=participant_id,
        share_amount=100_000,
    )
    db_session.add(cop)
    await db_session.commit()

    new_balance = await recalculate(db_session, participant_id)
    assert new_balance == -100_000  # owes their share


@pytest.mark.asyncio
async def test_recalculate_balance_includes_transfers(db_session):
    """Balance includes transfers received (minus) and sent (plus)."""
    tenant_id = uuid.uuid4()
    member1_id = uuid.uuid4()
    member2_id = uuid.uuid4()

    member1 = TenantMember(
        id=member1_id,
        tenant_id=tenant_id,
        name="Member1",
        balance=0,
        joined_at=datetime.now(),
    )
    member2 = TenantMember(
        id=member2_id,
        tenant_id=tenant_id,
        name="Member2",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([member1, member2])

    # Member1 sends 100k to Member2: Member1 +100k, Member2 -100k
    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=member1_id,
        to_member_id=member2_id,
        amount=100_000,
        created_by=member1_id,
    )
    db_session.add(transfer)
    await db_session.commit()

    balance1 = await recalculate(db_session, member1_id)
    balance2 = await recalculate(db_session, member2_id)

    assert balance1 == 100_000  # sent money, gets credit
    assert balance2 == -100_000  # received money, owes


@pytest.mark.asyncio
async def test_recalculate_balance_negative(db_session):
    """Balance can be negative."""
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

    # Member participates in cash out but hasn't paid anything: owes 100k
    payer_id = uuid.uuid4()
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=payer_id,
        paid_by=payer_id,  # someone else paid
        title="Court booking",
        category="booking",
        total_amount=300_000,
        split_type="equal",
        status="closed",
    )
    db_session.add(cash_out)

    cop = CashOutParticipant(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        member_id=member_id,
        share_amount=100_000,
    )
    db_session.add(cop)
    await db_session.commit()

    new_balance = await recalculate(db_session, member_id)
    assert new_balance == -100_000


@pytest.mark.asyncio
async def test_recalculate_balance_full_example(db_session):
    """Full example: payment 500k + cash out 300k split 3 ways, user paid."""
    tenant_id = uuid.uuid4()
    user_id = uuid.uuid4()
    other1_id = uuid.uuid4()
    other2_id = uuid.uuid4()

    user = TenantMember(
        id=user_id,
        tenant_id=tenant_id,
        name="User",
        balance=0,
        joined_at=datetime.now(),
    )
    other1 = TenantMember(
        id=other1_id,
        tenant_id=tenant_id,
        name="Other1",
        balance=0,
        joined_at=datetime.now(),
    )
    other2 = TenantMember(
        id=other2_id,
        tenant_id=tenant_id,
        name="Other2",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([user, other1, other2])

    # User paid 500k
    payment = Payment(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        member_id=user_id,
        amount=500_000,
        source="cash",
        status="verified",
    )
    db_session.add(payment)

    # User paid 300k for court, split 3 ways: 100k each
    # User: +300k (paid) - 100k (share) = +200k
    # Others: -100k each
    cash_out = CashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=user_id,
        paid_by=user_id,
        title="Court booking",
        category="booking",
        total_amount=300_000,
        split_type="equal",
        status="closed",
    )
    db_session.add(cash_out)

    cop1 = CashOutParticipant(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        member_id=user_id,
        share_amount=100_000,
    )
    cop2 = CashOutParticipant(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        member_id=other1_id,
        share_amount=100_000,
    )
    cop3 = CashOutParticipant(
        id=uuid.uuid4(),
        cash_out_id=cash_out.id,
        member_id=other2_id,
        share_amount=100_000,
    )
    db_session.add_all([cop1, cop2, cop3])
    await db_session.commit()

    user_balance = await recalculate(db_session, user_id)
    other1_balance = await recalculate(db_session, other1_id)
    other2_balance = await recalculate(db_session, other2_id)

    assert user_balance == 700_000  # 500k payment + 200k from cash out
    assert other1_balance == -100_000
    assert other2_balance == -100_000


@pytest.mark.asyncio
async def test_balance_zero_with_no_activity(db_session):
    """New member with no activity has zero balance."""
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
    await db_session.commit()

    new_balance = await recalculate(db_session, member_id)
    assert new_balance == 0
