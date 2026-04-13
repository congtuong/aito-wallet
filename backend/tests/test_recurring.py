import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.models.cash_out import CashOut
from app.models.recurring_cash_out import RecurringCashOut
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.services.recurring.service import RecurringService


@pytest.mark.asyncio
async def test_create_recurring(db_session):
    """Test creating a recurring cash out."""
    # Create tenant and members
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    member2 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=1000
    )
    db_session.add(member1)
    db_session.add(member2)
    await db_session.flush()

    service = RecurringService(db_session)

    recurring = await service.create(
        tenant_id=tenant.id,
        title="Weekly Court Booking",
        category="booking",
        total_amount=200000,
        split_type="equal",
        participant_ids=[member1.id, member2.id],
        cron_pattern="weekly:tue",
        paid_by=member1.id,
        created_by=member1.id,
    )

    assert recurring.id is not None
    assert recurring.title == "Weekly Court Booking"
    assert recurring.category == "booking"
    assert recurring.total_amount == 200000
    assert recurring.split_type == "equal"
    assert recurring.cron_pattern == "weekly:tue"
    assert recurring.is_active is True
    assert recurring.next_run is not None
    assert recurring.paid_by == member1.id
    assert recurring.created_by == member1.id


@pytest.mark.asyncio
async def test_create_recurring_with_custom_splits(db_session):
    """Test creating recurring cash out with custom splits."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    member2 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=1000
    )
    db_session.add(member1)
    db_session.add(member2)
    await db_session.flush()

    service = RecurringService(db_session)

    custom_splits = {str(member1.id): 150000, str(member2.id): 50000}
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Custom Split Recurring",
        category="other",
        total_amount=200000,
        split_type="custom",
        participant_ids=[member1.id, member2.id],
        custom_splits=custom_splits,
        cron_pattern="monthly:1",
        paid_by=member1.id,
        created_by=member1.id,
    )

    assert recurring.split_type == "custom"
    # Verify custom_splits are stored correctly
    import json
    stored_splits = json.loads(recurring.custom_splits) if recurring.custom_splits else {}
    assert stored_splits == custom_splits


@pytest.mark.asyncio
async def test_next_run_calculated_weekly(db_session):
    """Test next_run calculation for weekly pattern."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)

    # Test weekly patterns
    weekly_patterns = ["weekly:mon", "weekly:tue", "weekly:wed", "weekly:thu", "weekly:fri", "weekly:sat", "weekly:sun"]

    for pattern in weekly_patterns:
        recurring = await service.create(
            tenant_id=tenant.id,
            title=f"Weekly {pattern}",
            category="booking",
            total_amount=100000,
            split_type="equal",
            participant_ids=[member.id],
            cron_pattern=pattern,
            paid_by=member.id,
            created_by=member.id,
        )

        assert recurring.next_run is not None
        # next_run should be in the future (0-7 days from now)
        now = datetime.now(timezone.utc)
        days_until_next = (recurring.next_run - now).days
        assert 0 <= days_until_next <= 7


@pytest.mark.asyncio
async def test_next_run_calculated_monthly(db_session):
    """Test next_run calculation for monthly pattern."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)

    # Test day of month patterns (1-28)
    for day in [1, 15, 28]:
        recurring = await service.create(
            tenant_id=tenant.id,
            title=f"Monthly on day {day}",
            category="other",
            total_amount=100000,
            split_type="equal",
            participant_ids=[member.id],
            cron_pattern=f"monthly:{day}",
            paid_by=member.id,
            created_by=member.id,
        )

        assert recurring.next_run is not None
        # next_run should be on the specified day
        assert recurring.next_run.day == day or (
            # If today is past the day, next month
            (day < datetime.now(timezone.utc).day and recurring.next_run > datetime.now(timezone.utc))
        )


@pytest.mark.asyncio
async def test_toggle_pause_resume(db_session):
    """Test toggling pause/resume on recurring cash out."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)

    recurring = await service.create(
        tenant_id=tenant.id,
        title="Test Recurring",
        category="other",
        total_amount=100000,
        split_type="equal",
        participant_ids=[member.id],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    assert recurring.is_active is True

    # Pause
    paused = await service.toggle(recurring.id)
    assert paused.is_active is False

    # Resume
    resumed = await service.toggle(recurring.id)
    assert resumed.is_active is True


@pytest.mark.asyncio
async def test_list_recurring_by_tenant(db_session):
    """Test listing recurring cash outs by tenant."""
    tenant1 = Tenant(id=uuid.uuid4(), name="Tenant 1", invite_code="test1")
    tenant2 = Tenant(id=uuid.uuid4(), name="Tenant 2", invite_code="test2")
    db_session.add(tenant1)
    db_session.add(tenant2)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant1.id, name="Member 1", balance=1000
    )
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)

    # Create recurring for tenant1
    await service.create(
        tenant_id=tenant1.id,
        title="Recurring 1",
        category="booking",
        total_amount=100000,
        split_type="equal",
        participant_ids=[member.id],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    await service.create(
        tenant_id=tenant1.id,
        title="Recurring 2",
        category="coaching",
        total_amount=200000,
        split_type="equal",
        participant_ids=[member.id],
        cron_pattern="monthly:1",
        paid_by=member.id,
        created_by=member.id,
    )

    # Create recurring for tenant2
    await service.create(
        tenant_id=tenant2.id,
        title="Recurring 3",
        category="other",
        total_amount=150000,
        split_type="equal",
        participant_ids=[member.id],
        cron_pattern="weekly:wed",
        paid_by=member.id,
        created_by=member.id,
    )

    # List tenant1's recurring
    tenant1_recurring = await service.list(tenant_id=tenant1.id)
    assert len(tenant1_recurring) == 2

    # List tenant2's recurring
    tenant2_recurring = await service.list(tenant_id=tenant2.id)
    assert len(tenant2_recurring) == 1


@pytest.mark.asyncio
async def test_list_recurring_with_filters(db_session):
    """Test listing recurring cash outs with filters."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)

    # Create active recurring
    await service.create(
        tenant_id=tenant.id,
        title="Active Booking",
        category="booking",
        total_amount=100000,
        split_type="equal",
        participant_ids=[member.id],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    # Create paused recurring
    paused = await service.create(
        tenant_id=tenant.id,
        title="Paused Coaching",
        category="coaching",
        total_amount=200000,
        split_type="equal",
        participant_ids=[member.id],
        cron_pattern="monthly:1",
        paid_by=member.id,
        created_by=member.id,
    )
    await service.toggle(paused.id)

    # Filter by category
    bookings = await service.list(tenant_id=tenant.id, category="booking")
    assert len(bookings) == 1
    assert bookings[0].category == "booking"

    # Filter by is_active
    active_only = await service.list(tenant_id=tenant.id, is_active=True)
    assert len(active_only) == 1

    paused_only = await service.list(tenant_id=tenant.id, is_active=False)
    assert len(paused_only) == 1


@pytest.mark.asyncio
async def test_delete_recurring(db_session):
    """Test deleting a recurring cash out."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)

    recurring = await service.create(
        tenant_id=tenant.id,
        title="To Delete",
        category="other",
        total_amount=100000,
        split_type="equal",
        participant_ids=[member.id],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    recurring_id = recurring.id

    # Delete
    result = await service.delete(recurring_id)
    assert result is True

    # Verify deleted
    deleted = await service.get(recurring_id)
    assert deleted is None


@pytest.mark.asyncio
async def test_execute_recurring_creates_cash_out(db_session):
    """Test executing a recurring cash out creates a cash out."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    member2 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=1000
    )
    db_session.add(member1)
    db_session.add(member2)
    await db_session.flush()

    service = RecurringService(db_session)

    recurring = await service.create(
        tenant_id=tenant.id,
        title="Weekly Court Booking",
        category="booking",
        total_amount=200000,
        split_type="equal",
        participant_ids=[member1.id, member2.id],
        cron_pattern="weekly:tue",
        paid_by=member1.id,
        created_by=member1.id,
    )

    # Execute recurring
    cash_out = await service.execute(recurring.id)

    assert cash_out is not None
    assert cash_out.title == "Weekly Court Booking"
    assert cash_out.category == "booking"
    assert cash_out.total_amount == 200000
    assert cash_out.tenant_id == tenant.id
    assert cash_out.paid_by == member1.id

    # Verify recurring's next_run is updated
    updated_recurring = await service.get(recurring.id)
    assert updated_recurring.next_run is not None
    # next_run should be in the future
    assert updated_recurring.next_run > datetime.now(timezone.utc)


@pytest.mark.asyncio
async def test_execute_recurring_with_custom_splits(db_session):
    """Test executing recurring with custom splits creates cash out correctly."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    member2 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=1000
    )
    db_session.add(member1)
    db_session.add(member2)
    await db_session.flush()

    service = RecurringService(db_session)

    custom_splits = {str(member1.id): 150000, str(member2.id): 50000}
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Custom Split Recurring",
        category="other",
        total_amount=200000,
        split_type="custom",
        participant_ids=[member1.id, member2.id],
        custom_splits=custom_splits,
        cron_pattern="monthly:1",
        paid_by=member1.id,
        created_by=member1.id,
    )

    # Execute recurring
    cash_out = await service.execute(recurring.id)

    # Verify cash out created with custom splits
    from sqlalchemy import select
    from app.models.cash_out import CashOutParticipant

    stmt = select(CashOutParticipant).where(CashOutParticipant.cash_out_id == cash_out.id)
    result = await db_session.execute(stmt)
    participants = list(result.scalars().all())

    assert len(participants) == 2

    member1_share = next((p for p in participants if p.member_id == member1.id), None)
    member2_share = next((p for p in participants if p.member_id == member2.id), None)

    assert member1_share is not None
    assert member2_share is not None
    assert member1_share.share_amount == 150000
    assert member2_share.share_amount == 50000


@pytest.mark.asyncio
async def test_execute_inactive_recurring_fails(db_session):
    """Test executing an inactive recurring cash out fails."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)

    recurring = await service.create(
        tenant_id=tenant.id,
        title="Test Recurring",
        category="other",
        total_amount=100000,
        split_type="equal",
        participant_ids=[member.id],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    # Pause recurring
    await service.toggle(recurring.id)

    # Try to execute - should fail
    with pytest.raises(ValueError, match="Cannot execute inactive recurring cash out"):
        await service.execute(recurring.id)


@pytest.mark.asyncio
async def test_get_recurring(db_session):
    """Test getting a recurring cash out by ID."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)

    recurring = await service.create(
        tenant_id=tenant.id,
        title="Test Recurring",
        category="other",
        total_amount=100000,
        split_type="equal",
        participant_ids=[member.id],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    # Get recurring
    found = await service.get(recurring.id)
    assert found is not None
    assert found.id == recurring.id
    assert found.title == "Test Recurring"

    # Get non-existent
    not_found = await service.get(uuid.uuid4())
    assert not_found is None


@pytest.mark.asyncio
async def test_create_recurring_validates_paid_by_in_participants(db_session):
    """Test that paid_by must be in participant_ids."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    member2 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=1000
    )
    db_session.add(member1)
    db_session.add(member2)
    await db_session.flush()

    service = RecurringService(db_session)

    # paid_by is not in participant_ids - should fail
    with pytest.raises(ValueError, match="paid_by must be a participant"):
        await service.create(
            tenant_id=tenant.id,
            title="Test Recurring",
            category="other",
            total_amount=100000,
            split_type="equal",
            participant_ids=[member2.id],  # member1 not in participants
            cron_pattern="weekly:tue",
            paid_by=member1.id,
            created_by=member1.id,
        )


@pytest.mark.asyncio
async def test_create_recurring_validates_split_type(db_session):
    """Test that invalid split_type raises error."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)

    # Invalid split_type
    with pytest.raises(ValueError, match="Unknown split_type"):
        await service.create(
            tenant_id=tenant.id,
            title="Test Recurring",
            category="other",
            total_amount=100000,
            split_type="invalid",
            participant_ids=[member.id],
            cron_pattern="weekly:tue",
            paid_by=member.id,
            created_by=member.id,
        )


@pytest.mark.asyncio
async def test_update_recurring(db_session):
    """Test updating a recurring cash out."""
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000
    )
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)

    recurring = await service.create(
        tenant_id=tenant.id,
        title="Original Title",
        category="booking",
        total_amount=100000,
        split_type="equal",
        participant_ids=[member.id],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    # Update
    updated = await service.update(
        recurring.id,
        title="Updated Title",
        total_amount=150000,
    )

    assert updated.title == "Updated Title"
    assert updated.total_amount == 150000
    assert updated.category == "booking"  # Unchanged
