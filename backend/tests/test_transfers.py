import uuid
from datetime import datetime
import pytest
from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.transfers.service import TransferService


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

    # Create pending settlement transfer for cash out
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

    assert from_member.balance == -50_000
    assert to_member.balance == 50_000
    assert payer.balance == 0
    assert transfer.amount == 50_000

    await service.delete(tenant_id, transfer.id)
    await db_session.refresh(from_member)
    await db_session.refresh(to_member)
    await db_session.refresh(payer)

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

    transfers, total = await service.list(tenant_id)
    assert len(transfers) == 2
    assert total == 2
    # Both transfers share a ``created_at`` (it is the transaction
    # timestamp), so their relative order is decided by the tie-break,
    # not by insertion. Assert the set, not the positions.
    by_amount = {t.amount: t for t in transfers}
    assert by_amount[50_000].status == "completed"
    assert by_amount[30_000].status == "pending"


@pytest.mark.asyncio
async def test_delete_manual_transfer_success(db_session):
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
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=50_000,
        created_by=created_by,
        status="completed",
    )

    # Deleting a manual transfer succeeds
    success = await service.delete(tenant_id, transfer.id)
    assert success is True


@pytest.mark.asyncio
async def test_delete_webhook_settled_transfer_fails(db_session):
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
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=50_000,
        created_by=created_by,
        status="completed",
    )

    # Set settled_by_webhook_id
    transfer.settled_by_webhook_id = uuid.uuid4()
    await db_session.commit()

    # Deleting a webhook settled transfer raises ValueError
    with pytest.raises(
        ValueError, match="Cannot delete a transfer settled via webhook"
    ):
        await service.delete(tenant_id, transfer.id)


@pytest.mark.asyncio
async def test_delete_webhook_linked_transfer_fails(db_session):
    from courtpay.models.payment import PaymentWebhook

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
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=from_member_id,
        to_id=to_member_id,
        amount=50_000,
        created_by=created_by,
        status="completed",
    )

    webhook = PaymentWebhook(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        provider="sepay",
        parser_type="sepay",
        provider_transaction_id="TX123",
        status="completed",
        matched_transfer_id=transfer.id,
        parsed_payload={},
    )
    db_session.add(webhook)
    await db_session.commit()

    # Deleting a transfer linked to a payment webhook raises ValueError
    with pytest.raises(
        ValueError, match="Cannot delete a transfer linked to a payment webhook"
    ):
        await service.delete(tenant_id, transfer.id)


# --- Phase 01 (domain consolidation): update a transfer ---

# The rules pinned here: only manual transfers are editable; a webhook-settled
# transfer is an immutable source of truth; the payer may edit the description
# but never the amount or the settlement status (that is the accountant's
# signature `/payments/{id}/approve` exists to collect), the receiver may
# approve or refuse a pending/progressing debt, and admins may do anything.


async def _make_transfer_pair(db_session, *, role_a="member", role_b="member"):
    tenant_id = uuid.uuid4()
    member_a = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Sender",
        role=role_a,
        balance=0,
        joined_at=datetime.now(),
    )
    member_b = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Receiver",
        role=role_b,
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add_all([member_a, member_b])
    await db_session.flush()
    return tenant_id, member_a, member_b


@pytest.mark.asyncio
async def test_payer_cannot_change_transfer_amount(db_session):
    """The payer must not be able to shrink the debt they owe.

    `PATCH status/amount` used to accept the sender, so a debtor could set the
    amount to 1 VND (or the status to completed) and erase the debt without the
    receiver ever approving it.
    """
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        description="Court",
        created_by=sender.id,
        status="pending",
    )

    with pytest.raises(ValueError, match="only admins/owners can change"):
        await service.update(
            tenant_id=tenant_id,
            transfer_id=transfer.id,
            actor_member_id=sender.id,
            amount=80_000,
        )

    await db_session.refresh(transfer)
    assert transfer.amount == 50_000


@pytest.mark.asyncio
async def test_payer_cannot_settle_their_own_debt(db_session):
    """Only the receiver (or an admin) may complete a pending debt."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        created_by=sender.id,
        status="pending",
    )

    with pytest.raises(ValueError, match="only the receiver can approve"):
        await service.update(
            tenant_id=tenant_id,
            transfer_id=transfer.id,
            actor_member_id=sender.id,
            status="completed",
        )

    await db_session.refresh(transfer)
    assert transfer.status == "pending"


@pytest.mark.asyncio
async def test_receiver_can_complete_a_pending_debt(db_session):
    """The creditor confirms the cash was received."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        created_by=sender.id,
        status="progressing",
    )

    updated = await service.update(
        tenant_id=tenant_id,
        transfer_id=transfer.id,
        actor_member_id=receiver.id,
        status="completed",
    )

    assert updated.status == "completed"
    assert updated.paid_amount == updated.amount


@pytest.mark.asyncio
async def test_receiver_cannot_change_the_amount_or_reopen(db_session):
    """The creditor cannot inflate the debt either, nor resurrect a settled one."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        created_by=sender.id,
        status="pending",
    )

    with pytest.raises(ValueError, match="only admins/owners can change"):
        await service.update(
            tenant_id=tenant_id,
            transfer_id=transfer.id,
            actor_member_id=receiver.id,
            amount=500_000,
        )

    completed = await service.update(
        tenant_id=tenant_id,
        transfer_id=transfer.id,
        actor_member_id=receiver.id,
        status="completed",
    )
    assert completed.status == "completed"

    with pytest.raises(ValueError, match="Cannot .* a transfer with status"):
        await service.update(
            tenant_id=tenant_id,
            transfer_id=transfer.id,
            actor_member_id=receiver.id,
            status="pending",
        )


@pytest.mark.asyncio
async def test_receiver_can_update_transfer_description(db_session):
    """The receiver may edit the description."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        description="Court",
        created_by=sender.id,
        status="pending",
    )

    updated = await service.update(
        tenant_id=tenant_id,
        transfer_id=transfer.id,
        actor_member_id=receiver.id,
        description="Court + shuttles",
    )

    assert updated.description == "Court + shuttles"


@pytest.mark.asyncio
async def test_admin_can_update_transfer(db_session):
    """An admin may edit any transfer in the tenant."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)
    admin = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Admin",
        role="admin",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(admin)
    await db_session.flush()

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        created_by=sender.id,
        status="pending",
    )

    updated = await service.update(
        tenant_id=tenant_id,
        transfer_id=transfer.id,
        actor_member_id=admin.id,
        status="cancelled",
    )

    assert updated.status == "cancelled"


@pytest.mark.asyncio
async def test_unrelated_member_cannot_update_transfer(db_session):
    """A member with no stake in the transfer is refused."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)
    outsider = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Outsider",
        role="member",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(outsider)
    await db_session.flush()

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        created_by=sender.id,
        status="pending",
    )

    with pytest.raises(ValueError, match="Access denied"):
        await service.update(
            tenant_id=tenant_id,
            transfer_id=transfer.id,
            actor_member_id=outsider.id,
            amount=1,
        )


@pytest.mark.asyncio
async def test_webhook_settled_transfer_cannot_be_updated(db_session):
    """A transfer a bank webhook settled is an immutable source of truth."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        created_by=sender.id,
        status="completed",
    )
    transfer.settled_by_webhook_id = uuid.uuid4()
    await db_session.flush()

    with pytest.raises(ValueError, match="Only manual transfers can be updated"):
        await service.update(
            tenant_id=tenant_id,
            transfer_id=transfer.id,
            actor_member_id=sender.id,
            amount=1,
        )


@pytest.mark.asyncio
async def test_update_rejects_non_positive_amount(db_session):
    """An amount of zero or less is refused."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        created_by=sender.id,
        status="pending",
    )

    admin = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Admin",
        role="admin",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(admin)
    await db_session.flush()

    with pytest.raises(ValueError, match="greater than 0"):
        await service.update(
            tenant_id=tenant_id,
            transfer_id=transfer.id,
            actor_member_id=admin.id,
            amount=0,
        )


@pytest.mark.asyncio
async def test_update_rejects_unknown_status(db_session):
    """An unknown status is refused rather than stored."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        created_by=sender.id,
        status="pending",
    )

    admin = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Admin",
        role="admin",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(admin)
    await db_session.flush()

    with pytest.raises(ValueError, match="Invalid status"):
        await service.update(
            tenant_id=tenant_id,
            transfer_id=transfer.id,
            actor_member_id=admin.id,
            status="teleported",
        )


@pytest.mark.asyncio
async def test_update_to_completed_settles_paid_amount(db_session):
    """Marking a transfer completed settles it — paid amount follows."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=sender.id,
        to_id=receiver.id,
        amount=50_000,
        created_by=sender.id,
        status="pending",
    )

    updated = await service.update(
        tenant_id=tenant_id,
        transfer_id=transfer.id,
        actor_member_id=receiver.id,
        status="completed",
    )

    assert updated.status == "completed"
    assert updated.paid_amount == updated.amount
    assert updated.completed_at is not None


@pytest.mark.asyncio
async def test_update_of_other_tenants_transfer_is_not_found(db_session):
    """A transfer of another tenant is invisible from here."""
    tenant_id, sender, _receiver = await _make_transfer_pair(db_session)
    other_tenant_id, other_sender, other_receiver = await _make_transfer_pair(
        db_session
    )

    service = TransferService(db_session)
    transfer = await service.create(
        tenant_id=other_tenant_id,
        cash_out_id=None,
        from_id=other_sender.id,
        to_id=other_receiver.id,
        amount=50_000,
        created_by=other_sender.id,
        status="pending",
    )

    with pytest.raises(ValueError, match="Transfer not found"):
        await service.update(
            tenant_id=tenant_id,
            transfer_id=transfer.id,
            actor_member_id=sender.id,
            amount=1,
        )


# --- Creation guardrails: amount sign, tenant scoping, archived parties ---


@pytest.mark.asyncio
async def test_create_rejects_non_positive_amount(db_session):
    """A negative amount flips the debt direction and can mint a balance."""
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)
    service = TransferService(db_session)

    for amount in (-1, 0):
        with pytest.raises(ValueError, match="greater than 0"):
            await service.create(
                tenant_id=tenant_id,
                cash_out_id=None,
                from_id=sender.id,
                to_id=receiver.id,
                amount=amount,
                created_by=sender.id,
                status="pending",
            )


@pytest.mark.asyncio
async def test_create_rejects_a_recipient_from_another_tenant(db_session):
    """Both parties must be members of the tenant the transfer is written to."""
    tenant_id, sender, _receiver = await _make_transfer_pair(db_session)
    other_tenant_id, _other_sender, foreign_member = await _make_transfer_pair(
        db_session
    )

    service = TransferService(db_session)
    with pytest.raises(ValueError, match="not found in this tenant"):
        await service.create(
            tenant_id=tenant_id,
            cash_out_id=None,
            from_id=sender.id,
            to_id=foreign_member.id,
            amount=50_000,
            created_by=sender.id,
            status="pending",
        )

    await db_session.refresh(foreign_member)
    assert foreign_member.balance == 0


@pytest.mark.asyncio
async def test_create_rejects_an_archived_member(db_session):
    tenant_id, sender, receiver = await _make_transfer_pair(db_session)
    receiver.archived_at = datetime.now()
    await db_session.flush()

    service = TransferService(db_session)
    with pytest.raises(ValueError, match="archived member"):
        await service.create(
            tenant_id=tenant_id,
            cash_out_id=None,
            from_id=sender.id,
            to_id=receiver.id,
            amount=50_000,
            created_by=sender.id,
            status="pending",
        )


@pytest.mark.asyncio
async def test_payer_cannot_settle_their_own_topup(db_session):
    """A topup's ``to_member_id`` is its payer, so it needs an admin to settle."""
    tenant_id, _sender, payer = await _make_transfer_pair(db_session)

    service = TransferService(db_session)
    topup = await service.create(
        tenant_id=tenant_id,
        cash_out_id=None,
        from_id=None,
        to_id=payer.id,
        amount=100_000,
        created_by=payer.id,
        status="pending",
    )

    with pytest.raises(ValueError, match="only an admin can settle a topup"):
        await service.update(
            tenant_id=tenant_id,
            transfer_id=topup.id,
            actor_member_id=payer.id,
            status="completed",
        )

    admin = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name="Admin",
        role="admin",
        balance=0,
        joined_at=datetime.now(),
    )
    db_session.add(admin)
    await db_session.flush()

    settled = await service.update(
        tenant_id=tenant_id,
        transfer_id=topup.id,
        actor_member_id=admin.id,
        status="completed",
    )
    assert settled.status == "completed"
