import json
import uuid
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.recurring import RecurringCashOutLineItemCreate
from courtpay.services.recurring.service import (
    RecurringPermissionDenied,
    RecurringService,
    _calculate_monthly_next_run,
)


def _line_item(
    *,
    description: str,
    quantity: int,
    unit_price: int,
    participant_ids,
    split_type: str = "equal",
    custom_amounts: dict[str, int] | None = None,
    percentages: dict[str, int] | None = None,
    discount_amount: int | None = None,
    participant_slots: dict[str, int] | None = None,
):
    payload = {
        "description": description,
        "quantity": quantity,
        "unit_price": unit_price,
        "split_type": split_type,
        "participant_ids": participant_ids,
    }

    if custom_amounts is not None:
        payload["custom_amounts"] = custom_amounts
    if percentages is not None:
        payload["percentages"] = percentages
    if discount_amount is not None:
        payload["discount_amount"] = discount_amount
    if participant_slots is not None:
        payload["participant_slots"] = participant_slots

    return payload


@pytest.mark.asyncio
async def test_create_recurring(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    member2 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=1000)
    db_session.add_all([member1, member2])
    await db_session.flush()

    recurring = await RecurringService(db_session).create(
        tenant_id=tenant.id,
        title="Weekly Court Booking",
        category="booking",
        line_items=[
            _line_item(
                description="Court",
                quantity=1,
                unit_price=200000,
                participant_ids=[member1.id, member2.id],
            )
        ],
        cron_pattern="weekly:tue",
        paid_by=member1.id,
        created_by=member1.id,
    )

    assert recurring.title == "Weekly Court Booking"
    assert recurring.total_amount == 200000
    assert recurring.next_run is not None


@pytest.mark.asyncio
async def test_create_recurring_with_multiple_lines(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    member2 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=1000)
    db_session.add_all([member1, member2])
    await db_session.flush()

    recurring = await RecurringService(db_session).create(
        tenant_id=tenant.id,
        title="Mixed recurring",
        category="other",
        line_items=[
            _line_item(
                description="Court",
                quantity=1,
                unit_price=200000,
                participant_ids=[member1.id, member2.id],
            ),
            _line_item(
                description="Shuttle",
                quantity=2,
                unit_price=25000,
                participant_ids=[member1.id],
            ),
        ],
        cron_pattern="monthly:1",
        paid_by=member1.id,
        created_by=member1.id,
    )

    assert recurring.total_amount == 250000


@pytest.mark.asyncio
async def test_next_run_calculated_weekly(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)
    for pattern in ["weekly:mon", "weekly:tue", "weekly:wed", "weekly:thu", "weekly:fri", "weekly:sat", "weekly:sun"]:
        recurring = await service.create(
            tenant_id=tenant.id,
            title=f"Weekly {pattern}",
            category="booking",
            line_items=[
                _line_item(
                    description="Court",
                    quantity=1,
                    unit_price=100000,
                    participant_ids=[member.id],
                )
            ],
            cron_pattern=pattern,
            paid_by=member.id,
            created_by=member.id,
        )
        assert recurring.next_run is not None
        assert 0 <= (recurring.next_run - datetime.now(timezone.utc)).days <= 7


@pytest.mark.asyncio
async def test_next_run_calculated_monthly(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)
    for day in [1, 15, 28]:
        recurring = await service.create(
            tenant_id=tenant.id,
            title=f"Monthly on day {day}",
            category="other",
            line_items=[
                _line_item(
                    description="Court",
                    quantity=1,
                    unit_price=100000,
                    participant_ids=[member.id],
                )
            ],
            cron_pattern=f"monthly:{day}",
            paid_by=member.id,
            created_by=member.id,
        )
        assert recurring.next_run is not None


def test_monthly_31_clamps_in_november_instead_of_raising():
    """monthly:31 on Nov 11 runs on Nov 30 (last day of a 30-day month)."""
    now = datetime(2026, 11, 11, 12, 0, tzinfo=timezone.utc)

    next_run = _calculate_monthly_next_run("31", now)

    assert next_run == datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)


def test_monthly_31_advance_from_january_clamps_to_february():
    """monthly:31 after Jan 31 advances to Feb 28/29, never raises."""
    now = datetime(2026, 1, 31, 12, 0, tzinfo=timezone.utc)

    next_run = _calculate_monthly_next_run("31", now)

    assert next_run == datetime(2026, 2, 28, 9, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_toggle_pause_resume(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Test Recurring",
        category="other",
        line_items=[
            _line_item(
                description="Court",
                quantity=1,
                unit_price=100000,
                participant_ids=[member.id],
            )
        ],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    paused = await service.toggle(tenant.id, recurring.id, member.id)
    assert paused.is_active is False
    resumed = await service.toggle(tenant.id, recurring.id, member.id)
    assert resumed.is_active is True


@pytest.mark.asyncio
async def test_recurring_mutations_require_creator_or_staff(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Auth Tenant", invite_code="auth123")
    db_session.add(tenant)
    await db_session.flush()
    creator = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Creator", balance=0, role="member"
    )
    other = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Other", balance=0, role="member"
    )
    admin = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Admin", balance=0, role="admin"
    )
    db_session.add_all([creator, other, admin])
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        created_by=creator.id,
        paid_by=creator.id,
        title="Weekly court",
        category="booking",
        line_items=[
            _line_item(
                description="Court",
                quantity=1,
                unit_price=120000,
                participant_ids=[creator.id],
            )
        ],
        cron_pattern="weekly:tue",
    )

    with pytest.raises(RecurringPermissionDenied):
        await service.update(tenant.id, recurring.id, other.id, title="Hijacked")

    updated = await service.update(tenant.id, recurring.id, creator.id, title="Mine")
    assert updated.title == "Mine"
    toggled = await service.toggle(tenant.id, recurring.id, admin.id)
    assert toggled.is_active is False


@pytest.mark.asyncio
async def test_list_recurring_by_tenant(db_session):
    tenant1 = Tenant(id=uuid.uuid4(), name="Tenant 1", invite_code="test1")
    tenant2 = Tenant(id=uuid.uuid4(), name="Tenant 2", invite_code="test2")
    db_session.add_all([tenant1, tenant2])
    await db_session.flush()

    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant1.id, name="Member 1", balance=1000)
    member_tenant2 = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant2.id, name="Member 2", balance=1000
    )
    db_session.add_all([member, member_tenant2])
    await db_session.flush()

    service = RecurringService(db_session)
    await service.create(
        tenant_id=tenant1.id,
        title="Recurring 1",
        category="booking",
        line_items=[_line_item(description="Court", quantity=1, unit_price=100000, participant_ids=[member.id])],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )
    await service.create(
        tenant_id=tenant1.id,
        title="Recurring 2",
        category="coaching",
        line_items=[_line_item(description="Coach", quantity=1, unit_price=200000, participant_ids=[member.id])],
        cron_pattern="monthly:1",
        paid_by=member.id,
        created_by=member.id,
    )
    await service.create(
        tenant_id=tenant2.id,
        title="Recurring 3",
        category="other",
        line_items=[
            _line_item(
                description="Other",
                quantity=1,
                unit_price=150000,
                participant_ids=[member_tenant2.id],
            )
        ],
        cron_pattern="weekly:wed",
        paid_by=member_tenant2.id,
        created_by=member_tenant2.id,
    )

    items1, total1 = await service.list(tenant_id=tenant1.id)
    assert len(items1) == 2
    items2, total2 = await service.list(tenant_id=tenant2.id)
    assert len(items2) == 1


@pytest.mark.asyncio
async def test_list_recurring_with_filters(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)
    await service.create(
        tenant_id=tenant.id,
        title="Active Booking",
        category="booking",
        line_items=[_line_item(description="Court", quantity=1, unit_price=100000, participant_ids=[member.id])],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )
    paused = await service.create(
        tenant_id=tenant.id,
        title="Paused Coaching",
        category="coaching",
        line_items=[_line_item(description="Coach", quantity=1, unit_price=200000, participant_ids=[member.id])],
        cron_pattern="monthly:1",
        paid_by=member.id,
        created_by=member.id,
    )
    await service.toggle(tenant.id, paused.id, member.id)

    items_cat, total_cat = await service.list(tenant_id=tenant.id, category="booking")
    assert len(items_cat) == 1
    items_active, total_active = await service.list(tenant_id=tenant.id, is_active=True)
    assert len(items_active) == 1
    items_inactive, total_inactive = await service.list(tenant_id=tenant.id, is_active=False)
    assert len(items_inactive) == 1


@pytest.mark.asyncio
async def test_delete_recurring(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        title="To Delete",
        category="other",
        line_items=[_line_item(description="Court", quantity=1, unit_price=100000, participant_ids=[member.id])],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    assert await service.delete(tenant.id, recurring.id, member.id) is True
    assert await service.get(tenant.id, recurring.id) is None


@pytest.mark.asyncio
async def test_execute_recurring_creates_cash_out(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    member2 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=1000)
    db_session.add_all([member1, member2])
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Weekly Court Booking",
        category="booking",
        line_items=[
            _line_item(
                description="Court",
                quantity=1,
                unit_price=200000,
                participant_ids=[member1.id, member2.id],
            )
        ],
        cron_pattern="weekly:tue",
        paid_by=member1.id,
        created_by=member1.id,
    )

    cash_out = await service.execute(tenant.id, recurring.id, member1.id)

    assert "Weekly Court Booking" in cash_out.title
    assert cash_out.total_amount == 200000
    assert len(cash_out.line_items) == 1
    assert len(cash_out.line_items[0].splits) == 2

    updated_recurring = await service.get(tenant.id, recurring.id)
    assert updated_recurring.next_run > datetime.now(timezone.utc)


@pytest.mark.asyncio
async def test_execute_inactive_recurring_fails(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Test Recurring",
        category="other",
        line_items=[_line_item(description="Court", quantity=1, unit_price=100000, participant_ids=[member.id])],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )
    await service.toggle(tenant.id, recurring.id, member.id)

    with pytest.raises(ValueError, match="Cannot execute inactive recurring cash out"):
        await service.execute(tenant.id, recurring.id, member.id)


@pytest.mark.asyncio
async def test_get_recurring(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Test Recurring",
        category="other",
        line_items=[_line_item(description="Court", quantity=1, unit_price=100000, participant_ids=[member.id])],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    found = await service.get(tenant.id, recurring.id)
    assert found is not None
    assert found.title == "Test Recurring"
    assert await service.get(tenant.id, uuid.uuid4()) is None


@pytest.mark.asyncio
async def test_update_recurring(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    db_session.add(member)
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Original Title",
        category="booking",
        line_items=[_line_item(description="Court", quantity=1, unit_price=100000, participant_ids=[member.id])],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    updated = await service.update(
        tenant.id,
        recurring.id,
        member.id,
        title="Updated Title",
        line_items=[_line_item(description="Court", quantity=1, unit_price=150000, participant_ids=[member.id])],
    )

    assert updated.title == "Updated Title"
    assert updated.total_amount == 150000


@pytest.mark.asyncio
async def test_update_recurring_can_change_category_and_paid_by(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    member2 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=1000)
    db_session.add_all([member1, member2])
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Original Title",
        category="booking",
        line_items=[_line_item(description="Court", quantity=1, unit_price=100000, participant_ids=[member1.id])],
        cron_pattern="weekly:tue",
        paid_by=member1.id,
        created_by=member1.id,
    )

    updated = await service.update(
        tenant.id,
        recurring.id,
        member1.id,
        category="equipment",
        paid_by=member2.id,
    )

    assert updated.category == "equipment"
    assert updated.paid_by == member2.id


@pytest.mark.asyncio
async def test_execute_recurring_preserves_custom_split_configuration(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=1000)
    member2 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=1000)
    member3 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 3", balance=1000)
    db_session.add_all([member1, member2, member3])
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Custom split snack run",
        category="ministop",
        line_items=[
            _line_item(
                description="Snacks",
                quantity=1,
                unit_price=120000,
                participant_ids=[member1.id, member2.id, member3.id],
                split_type="custom",
                custom_amounts={
                    str(member1.id): 20000,
                    str(member2.id): 40000,
                    str(member3.id): 60000,
                },
            )
        ],
        cron_pattern="weekly:tue",
        paid_by=member1.id,
        created_by=member1.id,
    )

    cash_out = await service.execute(tenant.id, recurring.id, member1.id)
    splits = {split.member_id: split.share_amount for split in cash_out.line_items[0].splits}

    assert splits == {
        member1.id: 20000,
        member2.id: 40000,
        member3.id: 60000,
    }


@pytest.mark.asyncio
async def test_create_recurring_with_fractional_quantity(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Fraction Recurring", invite_code="frac123")
    db_session.add(tenant)
    await db_session.flush()
    member = TenantMember(
        id=uuid.uuid4(), tenant_id=tenant.id, name="Member", balance=0
    )
    db_session.add(member)
    await db_session.flush()

    recurring = await RecurringService(db_session).create(
        tenant_id=tenant.id,
        title="Fractional recurring",
        category="equipment",
        line_items=[
            _line_item(
                description="Shuttles",
                quantity=1.5,
                unit_price=30_000,
                participant_ids=[member.id],
            )
        ],
        cron_pattern="weekly:tue",
        paid_by=member.id,
        created_by=member.id,
    )

    assert recurring.total_amount == 45_000


@pytest.mark.asyncio
async def test_create_recurring_stores_participant_slots(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Slots Tenant", invite_code="slots123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=0)
    member2 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=0)
    db_session.add_all([member1, member2])
    await db_session.flush()

    recurring = await RecurringService(db_session).create(
        tenant_id=tenant.id,
        title="Slotted recurring",
        category="booking",
        line_items=[
            _line_item(
                description="Court",
                quantity=1,
                unit_price=120_000,
                participant_ids=[member1.id, member2.id],
                participant_slots={str(member1.id): 2, str(member2.id): 1},
            )
        ],
        cron_pattern="weekly:tue",
        paid_by=member1.id,
        created_by=member1.id,
    )

    stored = json.loads(recurring.line_items)
    assert stored[0]["participant_slots"] == {
        str(member1.id): 2,
        str(member2.id): 1,
    }
    # Slots weight the shares, never the line amount or the template total.
    assert recurring.total_amount == 120_000
    assert stored[0]["amount"] == 120_000


@pytest.mark.asyncio
async def test_execute_recurring_applies_participant_slots(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Slots Tenant", invite_code="slots123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=0)
    member2 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=0)
    db_session.add_all([member1, member2])
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Slotted recurring",
        category="booking",
        line_items=[
            _line_item(
                description="Court",
                quantity=1,
                unit_price=120_000,
                participant_ids=[member1.id, member2.id],
                participant_slots={str(member1.id): 2, str(member2.id): 1},
            )
        ],
        cron_pattern="weekly:tue",
        paid_by=member1.id,
        created_by=member1.id,
    )

    cash_out = await service.execute(tenant.id, recurring.id, member1.id)

    splits = {split.member_id: split for split in cash_out.line_items[0].splits}
    assert splits[member1.id].share_amount == 80_000
    assert splits[member2.id].share_amount == 40_000
    assert splits[member1.id].slot_count == 2
    assert splits[member2.id].slot_count == 1
    assert cash_out.total_amount == 120_000


@pytest.mark.asyncio
async def test_execute_recurring_legacy_template_without_slots(db_session):
    tenant = Tenant(id=uuid.uuid4(), name="Legacy Tenant", invite_code="legacy123")
    db_session.add(tenant)
    await db_session.flush()

    member1 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 1", balance=0)
    member2 = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Member 2", balance=0)
    db_session.add_all([member1, member2])
    await db_session.flush()

    service = RecurringService(db_session)
    recurring = await service.create(
        tenant_id=tenant.id,
        title="Legacy recurring",
        category="booking",
        line_items=[
            _line_item(
                description="Court",
                quantity=1,
                unit_price=120_000,
                participant_ids=[member1.id, member2.id],
            )
        ],
        cron_pattern="weekly:tue",
        paid_by=member1.id,
        created_by=member1.id,
    )

    # Simulate a row written before slots existed: no key at all.
    stored = json.loads(recurring.line_items)
    stored[0].pop("participant_slots", None)
    recurring.line_items = json.dumps(stored)
    await db_session.flush()

    cash_out = await service.execute(tenant.id, recurring.id, member1.id)

    splits = {split.member_id: split for split in cash_out.line_items[0].splits}
    assert splits[member1.id].share_amount == 60_000
    assert splits[member2.id].share_amount == 60_000
    assert splits[member1.id].slot_count == 1
    assert splits[member2.id].slot_count == 1


def test_recurring_line_item_rejects_slots_on_non_equal_split():
    member_id = uuid.uuid4()

    with pytest.raises(ValidationError, match="only supported for equal splits"):
        RecurringCashOutLineItemCreate(
            description="Snacks",
            unit_price=100_000,
            split_type="custom",
            participant_ids=[member_id],
            custom_amounts={str(member_id): 100_000},
            participant_slots={str(member_id): 2},
        )


def test_recurring_line_item_rejects_invalid_slot_maps():
    member_id = uuid.uuid4()
    other_id = uuid.uuid4()

    with pytest.raises(ValidationError, match="non-participant"):
        RecurringCashOutLineItemCreate(
            description="Court",
            unit_price=100_000,
            participant_ids=[member_id],
            participant_slots={str(other_id): 2},
        )

    with pytest.raises(ValidationError, match="must be an integer >= 1"):
        RecurringCashOutLineItemCreate(
            description="Court",
            unit_price=100_000,
            participant_ids=[member_id],
            participant_slots={str(member_id): 0},
        )

    with pytest.raises(ValidationError, match="Total slots cannot exceed 1000"):
        RecurringCashOutLineItemCreate(
            description="Court",
            unit_price=100_000,
            participant_ids=[member_id, other_id],
            participant_slots={str(member_id): 600, str(other_id): 600},
        )


@pytest.mark.asyncio
async def test_create_recurring_rejects_slots_on_non_equal_split(db_session):
    """The service validates templates even when the schema is bypassed."""
    member_id = uuid.uuid4()

    with pytest.raises(ValueError, match="only supported for equal splits"):
        await RecurringService(db_session).create(
            tenant_id=uuid.uuid4(),
            created_by=member_id,
            paid_by=member_id,
            title="Custom split with slots",
            category="ministop",
            line_items=[
                _line_item(
                    description="Snacks",
                    quantity=1,
                    unit_price=100_000,
                    participant_ids=[member_id],
                    split_type="custom",
                    custom_amounts={str(member_id): 100_000},
                    participant_slots={str(member_id): 2},
                )
            ],
            cron_pattern="weekly:tue",
        )
