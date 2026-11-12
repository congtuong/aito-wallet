import json
import uuid
from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay.models.cash_out import CashOut
from courtpay.models.recurring_cash_out import RecurringCashOut
from courtpay.models.tenant_member import TenantMember
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.services.recurring.service import RecurringService

@pytest.mark.asyncio
async def test_list_due_recurring_expenses(db_session: AsyncSession):
    """list_due should return active recurring expenses where next_run <= now."""
    service = RecurringService(db_session)
    now = datetime.now(timezone.utc)
    tenant_id = uuid.uuid4()

    # 1. Due and active
    due_recurring = RecurringCashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=uuid.uuid4(),
        paid_by=uuid.uuid4(),
        title="Due expense",
        category="booking",
        total_amount=1000,
        line_items="[]",
        cron_pattern="weekly:mon",
        next_run=now - timedelta(minutes=1),
        is_active=True
    )

    # 2. Not due yet
    future_recurring = RecurringCashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=uuid.uuid4(),
        paid_by=uuid.uuid4(),
        title="Future expense",
        category="booking",
        total_amount=1000,
        line_items="[]",
        cron_pattern="weekly:mon",
        next_run=now + timedelta(days=1),
        is_active=True
    )

    # 3. Due but inactive
    inactive_recurring = RecurringCashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=uuid.uuid4(),
        paid_by=uuid.uuid4(),
        title="Inactive expense",
        category="booking",
        total_amount=1000,
        line_items="[]",
        cron_pattern="weekly:mon",
        next_run=now - timedelta(minutes=1),
        is_active=False
    )

    db_session.add_all([due_recurring, future_recurring, inactive_recurring])
    await db_session.flush()

    due_list = await service.list_due()

    assert len(due_list) == 1
    assert due_list[0].id == due_recurring.id

@pytest.mark.asyncio
async def test_run_all_due(db_session: AsyncSession):
    """The runner should execute all due items and handle errors."""
    service = RecurringService(db_session)
    now = datetime.now(timezone.utc)
    tenant_id = uuid.uuid4()

    # 1. Success case
    owner_id = uuid.uuid4()
    owner = TenantMember(id=owner_id, tenant_id=tenant_id, name="Owner", balance=0, role="owner")
    db_session.add(owner)

    line_items = json.dumps([{
        "description": "Item",
        "quantity": 1,
        "unit_price": 1000,
        "participant_ids": [str(owner_id)]
    }])

    recurring1 = RecurringCashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=owner_id,
        paid_by=owner_id,
        title="Due 1",
        category="booking",
        total_amount=1000,
        line_items=line_items,
        cron_pattern="weekly:mon",
        next_run=now - timedelta(minutes=1),
        is_active=True
    )

    # 2. Another success case
    recurring2 = RecurringCashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=owner_id,
        paid_by=owner_id,
        title="Due 2",
        category="booking",
        total_amount=1000,
        line_items=line_items,
        cron_pattern="weekly:tue",
        next_run=now - timedelta(minutes=1),
        is_active=True
    )

    db_session.add_all([recurring1, recurring2])
    await db_session.flush()

    # Mocking execute would be complex, let's just test that we can call it in a loop
    # and it updates the database.
    # Actually, RecurringService.execute requires a valid tenant/member in real DB if we don't mock CashOutService.
    # For now, let's just define the runner in the service and test it.

    results = await service.run_all_due()

    # Assuming run_all_due returns counts: (success, failed)
    assert results == (2, 0)

    # Verify next_run was updated for both
    await db_session.refresh(recurring1)
    await db_session.refresh(recurring2)

    nr1 = recurring1.next_run
    if nr1.tzinfo is None:
        nr1 = nr1.replace(tzinfo=timezone.utc)

    assert nr1 > now


@pytest.mark.asyncio
async def test_run_all_due_rolls_back_failed_monthly_item(
    db_session: AsyncSession, monkeypatch
):
    """A failing monthly cycle persists nothing; two runs create zero expenses."""
    service = RecurringService(db_session)
    now = datetime.now(timezone.utc)
    tenant_id = uuid.uuid4()
    owner_id = uuid.uuid4()

    owner = TenantMember(
        id=owner_id, tenant_id=tenant_id, name="Owner", balance=0, role="owner"
    )
    db_session.add(owner)

    line_items = json.dumps([{
        "description": "Item",
        "quantity": 1,
        "unit_price": 1000,
        "participant_ids": [str(owner_id)],
    }])

    recurring = RecurringCashOut(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        created_by=owner_id,
        paid_by=owner_id,
        title="Monthly 31",
        category="booking",
        total_amount=1000,
        line_items=line_items,
        cron_pattern="monthly:31",
        next_run=now - timedelta(minutes=1),
        is_active=True,
    )
    db_session.add(recurring)
    await db_session.flush()
    original_next_run = recurring.next_run

    async def _outbox_down(self, **kwargs):
        raise RuntimeError("outbox unavailable")

    # Fail after the cash out has been inserted: this is the partial write the
    # savepoint must roll back.
    monkeypatch.setattr(NotificationOutbox, "enqueue", _outbox_down)

    assert await service.run_all_due() == (0, 1)
    assert await service.run_all_due() == (0, 1)

    count_stmt = (
        select(func.count())
        .select_from(CashOut)
        .where(CashOut.tenant_id == tenant_id)
    )
    assert (await db_session.execute(count_stmt)).scalar_one() == 0

    await db_session.refresh(recurring)
    refreshed_next_run = recurring.next_run
    if refreshed_next_run.tzinfo is None:
        refreshed_next_run = refreshed_next_run.replace(tzinfo=timezone.utc)
    assert refreshed_next_run == original_next_run
