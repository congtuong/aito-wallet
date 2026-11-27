"""A client retry must not move money twice.

Settlement confirms and manual cash records used to be replayable: a partial
confirm stayed payable, so the same request applied twice; a retried cash
record consumed more debt. The clients now send ``Idempotency-Key`` and the
claim row is the authority.
"""

import uuid
from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.payment_application import PaymentApplication
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.services.payments.sepay import SePayParser
from courtpay.services.payments.service import PaymentService
from courtpay.services.settlements.service import SettlementService
from tests.conftest import create_closed_invoice


async def _member(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    name: str,
    *,
    role: str = "member",
) -> TenantMember:
    member = TenantMember(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        name=name,
        role=role,
        balance=0,
        joined_at=datetime.now(),
    )
    db.add(member)
    await db.flush()
    return member


async def _pending_transfer(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID | None,
    to_member_id: uuid.UUID,
    amount: int,
) -> Transfer:
    transfer = Transfer(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        amount=amount,
        description="test",
        created_by=from_member_id,
        status="pending",
        settlement_method="manual",
        source="manual",
    )
    db.add(transfer)
    await db.flush()
    return transfer


@pytest.mark.asyncio
async def test_partial_confirm_replay_with_same_key_applies_once(
    db_session: AsyncSession,
):
    tenant_id = uuid.uuid4()
    debtor = await _member(db_session, tenant_id, "Debtor")
    creditor = await _member(db_session, tenant_id, "Creditor")
    await _pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 100_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    first = await service.confirm_receipt(
        creditor, batch_id=batch.id, amount=40_000, idempotency_key="confirm-1"
    )
    replay = await service.confirm_receipt(
        creditor, batch_id=batch.id, amount=40_000, idempotency_key="confirm-1"
    )

    assert replay.id == first.id
    await db_session.refresh(batch)
    assert batch.paid_amount == 40_000
    assert batch.total_amount == 60_000
    assert batch.status == "pending"


@pytest.mark.asyncio
async def test_a_new_key_is_a_new_instalment(db_session: AsyncSession):
    """Two genuine payments of the same size carry two keys and both count."""
    tenant_id = uuid.uuid4()
    debtor = await _member(db_session, tenant_id, "Debtor")
    creditor = await _member(db_session, tenant_id, "Creditor")
    await _pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 100_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    await service.confirm_receipt(
        creditor, batch_id=batch.id, amount=40_000, idempotency_key="instalment-1"
    )
    await service.confirm_receipt(
        creditor, batch_id=batch.id, amount=40_000, idempotency_key="instalment-2"
    )

    await db_session.refresh(batch)
    assert batch.paid_amount == 80_000
    assert batch.total_amount == 20_000


@pytest.mark.asyncio
async def test_reused_key_with_a_different_amount_is_refused(
    db_session: AsyncSession,
):
    """A key identifies one request; reusing it for another amount is a bug."""
    tenant_id = uuid.uuid4()
    debtor = await _member(db_session, tenant_id, "Debtor")
    creditor = await _member(db_session, tenant_id, "Creditor")
    await _pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 100_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    await service.confirm_receipt(
        creditor, batch_id=batch.id, amount=40_000, idempotency_key="reused"
    )

    with pytest.raises(ValueError, match="different request"):
        await service.confirm_receipt(
            creditor, batch_id=batch.id, amount=30_000, idempotency_key="reused"
        )


@pytest.mark.asyncio
async def test_replayed_full_confirm_answers_with_the_paid_batch(
    db_session: AsyncSession,
):
    """The batch is already paid; the replay reads it instead of failing."""
    tenant_id = uuid.uuid4()
    debtor = await _member(db_session, tenant_id, "Debtor")
    creditor = await _member(db_session, tenant_id, "Creditor")
    await _pending_transfer(db_session, tenant_id, debtor.id, creditor.id, 50_000)
    await db_session.commit()

    service = SettlementService(db_session)
    batch = await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )

    await service.confirm_receipt(
        creditor, batch_id=batch.id, amount=50_000, idempotency_key="full-1"
    )
    replay = await service.confirm_receipt(
        creditor, batch_id=batch.id, amount=50_000, idempotency_key="full-1"
    )

    await db_session.refresh(batch)
    assert replay.status == "paid"
    assert batch.paid_amount == 50_000


@pytest.mark.asyncio
async def test_manual_payment_replay_returns_the_first_transfer(
    db_session: AsyncSession,
    test_tenant,
):
    """Cash recorded twice with one key consumes the debt once."""
    debtor = await _member(db_session, test_tenant.id, "Debtor")
    creditor = await _member(db_session, test_tenant.id, "Creditor")
    _cash_out, pending = await create_closed_invoice(
        db_session,
        tenant_id=test_tenant.id,
        paid_by_id=creditor.id,
        debtor_id=debtor.id,
        total_amount=300_000,  # the debtor's share is 150_000
    )
    await db_session.commit()

    service = PaymentService(db_session, SePayParser())
    first = await service.record_manual(
        test_tenant.id, debtor.id, 50_000, "Cash", idempotency_key="cash-1"
    )
    replay = await service.record_manual(
        test_tenant.id, debtor.id, 50_000, "Cash", idempotency_key="cash-1"
    )

    assert replay.id == first.id
    await db_session.refresh(pending)
    assert pending.paid_amount == 50_000

    applications = (
        (
            await db_session.execute(
                select(PaymentApplication).where(
                    PaymentApplication.tenant_id == test_tenant.id,
                    PaymentApplication.scope == "manual_payment",
                )
            )
        )
        .scalars()
        .all()
    )
    assert len(applications) == 1


@pytest.mark.asyncio
async def test_batch_insert_race_keeps_the_claim_and_the_payment(
    db_session: AsyncSession,
    test_tenant,
    monkeypatch,
):
    """A lost batch-insert race must not roll back the whole transaction.

    The loser's insert is one savepoint; its idempotency claim and the cash it
    already applied must survive, and the winner's batch must take the payment.
    """
    from sqlalchemy import text

    from courtpay.services.settlements.batches import SettlementBatchesMixin

    await db_session.execute(
        text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_settlement_batches_pending_pair "
            "ON settlement_batches (tenant_id, from_member_id, to_member_id) "
            "WHERE status = 'pending'"
        )
    )
    await db_session.commit()

    debtor = await _member(db_session, test_tenant.id, "Debtor")
    creditor = await _member(db_session, test_tenant.id, "Creditor")
    _cash_out, pending = await create_closed_invoice(
        db_session,
        tenant_id=test_tenant.id,
        paid_by_id=creditor.id,
        debtor_id=debtor.id,
        total_amount=300_000,
    )
    await db_session.commit()

    settlement = SettlementService(db_session)
    winner = await settlement.get_or_create_batch(
        tenant_id=test_tenant.id,
        from_member_id=debtor.id,
        to_member_id=creditor.id,
        created_by=debtor.id,
    )
    await db_session.commit()

    real_find = SettlementBatchesMixin._find_pending_batch
    calls = {"n": 0}

    async def misses_the_winner_once(self, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            return None
        return await real_find(self, *args, **kwargs)

    monkeypatch.setattr(
        SettlementBatchesMixin, "_find_pending_batch", misses_the_winner_once
    )

    service = PaymentService(db_session, SePayParser())
    result = await service.record_manual(
        test_tenant.id, debtor.id, 50_000, "Cash", idempotency_key="race-1"
    )

    assert result.id == pending.id
    claim = (
        await db_session.execute(
            select(PaymentApplication).where(
                PaymentApplication.idempotency_key == "race-1"
            )
        )
    ).scalar_one()
    assert claim.result_transfer_id == pending.id

    await db_session.refresh(winner)
    assert winner.paid_amount == 50_000


@pytest.mark.asyncio
async def test_verify_is_rejected_on_a_second_call(
    db_session: AsyncSession, test_tenant
):
    """A top-up verified once cannot be verified again (locked read)."""
    creditor = await _member(db_session, test_tenant.id, "Creditor", role="admin")
    depositor = await _member(db_session, test_tenant.id, "Depositor")
    topup = await _pending_transfer(
        db_session, test_tenant.id, None, depositor.id, 100_000
    )
    await db_session.commit()

    service = PaymentService(db_session, SePayParser())
    await service.verify(test_tenant.id, topup.id, creditor.id)

    with pytest.raises(ValueError, match="Cannot verify payment"):
        await service.verify(test_tenant.id, topup.id, creditor.id)
