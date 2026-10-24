import uuid
from datetime import datetime

import pytest

from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.members.balance import recalculate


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
async def test_recalculate_balance_from_payments(db_session):
    """Test that completed topup transfers (from_member_id=None) increase balance."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=member_id,
                tenant_id=tenant_id,
                name="John",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=admin_id,
                tenant_id=tenant_id,
                name="Admin",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=None,  # Topup
            to_member_id=member_id,
            amount=500_000,
            created_by=admin_id,
            status="completed",
            settlement_method="manual",
            source="manual",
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
    assert new_balance == 0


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
            status="pending",
            settlement_method="bank_transfer",
        )
    )
    await db_session.commit()

    balance1 = await recalculate(db_session, member1_id)
    balance2 = await recalculate(db_session, member2_id)

    assert balance1 == -100_000
    assert balance2 == 100_000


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
    admin_id = uuid.uuid4()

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
            TenantMember(
                id=admin_id,
                tenant_id=tenant_id,
                name="Admin",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    # Topup transfer instead of ManualPayment
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=None,  # Topup
            to_member_id=user_id,
            amount=500_000,
            created_by=admin_id,
            status="completed",
            settlement_method="manual",
            source="manual",
        )
    )
    await _add_closed_cash_out(
        db_session,
        tenant_id=tenant_id,
        paid_by=user_id,
        created_by=admin_id,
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


# ==================== NEW TDD TESTS ====================

@pytest.mark.asyncio
async def test_topup_transfer_increases_balance(db_session):
    """Transfer with from_member_id=None, status=completed increases member balance."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=member_id,
                tenant_id=tenant_id,
                name="John",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=admin_id,
                tenant_id=tenant_id,
                name="Admin",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    # Topup transfer (from_member_id=None)
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=None,  # Topup
            to_member_id=member_id,
            amount=500_000,
            created_by=admin_id,
            status="completed",
            settlement_method="manual",
            source="manual",
        )
    )
    await db_session.commit()

    new_balance = await recalculate(db_session, member_id)
    assert new_balance == 500_000


@pytest.mark.asyncio
async def test_pending_settlement_affects_balance(db_session):
    """Pending Transfer with both members: debtor balance negative, creditor positive."""
    tenant_id = uuid.uuid4()
    debtor_id = uuid.uuid4()
    creditor_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=debtor_id,
                tenant_id=tenant_id,
                name="Debtor",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=creditor_id,
                tenant_id=tenant_id,
                name="Creditor",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=admin_id,
                tenant_id=tenant_id,
                name="Admin",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    # Pending settlement
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=debtor_id,
            to_member_id=creditor_id,
            amount=100_000,
            created_by=admin_id,
            status="pending",
            settlement_method="bank_transfer",
        )
    )
    await db_session.commit()

    debtor_balance = await recalculate(db_session, debtor_id)
    creditor_balance = await recalculate(db_session, creditor_id)

    assert debtor_balance == -100_000
    assert creditor_balance == 100_000


@pytest.mark.asyncio
async def test_completed_settlement_no_balance_effect(db_session):
    """Completed Transfer with from_member_id != None has no balance effect."""
    tenant_id = uuid.uuid4()
    debtor_id = uuid.uuid4()
    creditor_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=debtor_id,
                tenant_id=tenant_id,
                name="Debtor",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=creditor_id,
                tenant_id=tenant_id,
                name="Creditor",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=admin_id,
                tenant_id=tenant_id,
                name="Admin",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    # Completed settlement - should not affect balance
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=debtor_id,
            to_member_id=creditor_id,
            amount=100_000,
            created_by=admin_id,
            status="completed",
            settlement_method="bank_transfer",
        )
    )
    await db_session.commit()

    debtor_balance = await recalculate(db_session, debtor_id)
    creditor_balance = await recalculate(db_session, creditor_id)

    assert debtor_balance == 0
    assert creditor_balance == 0


@pytest.mark.asyncio
async def test_mixed_topup_and_settlement(db_session):
    """Topup + pending settlement should give correct net balance."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    other_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=member_id,
                tenant_id=tenant_id,
                name="John",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=other_id,
                tenant_id=tenant_id,
                name="Other",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=admin_id,
                tenant_id=tenant_id,
                name="Admin",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    # Topup transfer
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=None,
            to_member_id=member_id,
            amount=500_000,
            created_by=admin_id,
            status="completed",
            settlement_method="manual",
            source="manual",
        )
    )
    # Pending settlement from member
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=member_id,
            to_member_id=other_id,
            amount=150_000,
            created_by=admin_id,
            status="pending",
            settlement_method="bank_transfer",
        )
    )
    # Pending settlement to member
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=other_id,
            to_member_id=member_id,
            amount=50_000,
            created_by=admin_id,
            status="pending",
            settlement_method="bank_transfer",
        )
    )
    await db_session.commit()

    # Balance = topup(500k) + received(50k) - sent(150k) = 400k
    member_balance = await recalculate(db_session, member_id)
    assert member_balance == 400_000


@pytest.mark.asyncio
async def test_rejected_topup_no_balance_effect(db_session):
    """Transfer with status=cancelled should have no balance effect."""
    tenant_id = uuid.uuid4()
    member_id = uuid.uuid4()
    admin_id = uuid.uuid4()

    db_session.add_all(
        [
            TenantMember(
                id=member_id,
                tenant_id=tenant_id,
                name="John",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=admin_id,
                tenant_id=tenant_id,
                name="Admin",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    # Cancelled topup - should not affect balance
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=None,
            to_member_id=member_id,
            amount=500_000,
            created_by=admin_id,
            status="cancelled",
            settlement_method="manual",
            source="manual",
        )
    )
    await db_session.commit()

    new_balance = await recalculate(db_session, member_id)
    assert new_balance == 0


@pytest.mark.asyncio
async def test_zero_sum_invariant(db_session):
    """All member balances sum to zero (excluding topups)."""
    tenant_id = uuid.uuid4()
    member1_id = uuid.uuid4()
    member2_id = uuid.uuid4()
    member3_id = uuid.uuid4()
    admin_id = uuid.uuid4()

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
            TenantMember(
                id=member3_id,
                tenant_id=tenant_id,
                name="Member3",
                balance=0,
                joined_at=datetime.now(),
            ),
            TenantMember(
                id=admin_id,
                tenant_id=tenant_id,
                name="Admin",
                balance=0,
                joined_at=datetime.now(),
            ),
        ]
    )

    # Pending settlement: member1 owes member2
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=member1_id,
            to_member_id=member2_id,
            amount=100_000,
            created_by=admin_id,
            status="pending",
            settlement_method="bank_transfer",
        )
    )
    # Pending settlement: member2 owes member3
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=member2_id,
            to_member_id=member3_id,
            amount=50_000,
            created_by=admin_id,
            status="pending",
            settlement_method="bank_transfer",
        )
    )
    # Topup for member1 (excluded from zero sum)
    db_session.add(
        Transfer(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_member_id=None,
            to_member_id=member1_id,
            amount=500_000,
            created_by=admin_id,
            status="completed",
            settlement_method="manual",
            source="manual",
        )
    )
    await db_session.commit()

    # Recalculate all balances
    balance1 = await recalculate(db_session, member1_id)
    balance2 = await recalculate(db_session, member2_id)
    balance3 = await recalculate(db_session, member3_id)

    # Member1: topup 500k + received 0 - sent 100k = 400k
    assert balance1 == 400_000
    # Member2: received 100k - sent 50k = 50k
    assert balance2 == 50_000
    # Member3: received 50k = 50k
    assert balance3 == 50_000
    # Zero sum invariant: excluding topups, all member balances should sum to zero
    # Sum of balances - topups = (-100k + 50k + 50k) = 0
    # Here: (400k - 500k) + 50k + 50k = 0
    assert (balance1 - 500_000) + balance2 + balance3 == 0
