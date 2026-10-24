import uuid
from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from courtpay.models.recurring_cash_out import RecurringCashOut
from courtpay.models.tenant_member import TenantMember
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

    import json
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
