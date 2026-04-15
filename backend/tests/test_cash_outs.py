import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cash_out import CashOut, CashOutParticipant
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.services.cash_outs.service import CashOutService


@pytest.mark.asyncio
class TestCashOutService:
    async def test_create_cash_out_equal_split(self, db_session: AsyncSession):
        """Create a cash out with equal split."""
        # Create tenant
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        # Create members
        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
        bob = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", balance=0)
        db_session.add_all([john, jane, bob])
        await db_session.flush()

        # Create cash out
        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Court booking",
            category="booking",
            line_items_data=[{"description": "Court booking", "quantity": 1, "unit_price": 300000}],
            split_type="equal",
            participant_ids=[john.id, jane.id, bob.id],
        )

        assert cash_out.id is not None
        assert cash_out.title == "Court booking"
        assert cash_out.total_amount == 300000
        assert cash_out.status == "open"

        # Check participants
        stmt = (
            __import__("sqlalchemy").select(CashOutParticipant)
            .where(CashOutParticipant.cash_out_id == cash_out.id)
            .order_by(CashOutParticipant.member_id)
        )
        result = await db_session.execute(stmt)
        participants = result.scalars().all()
        assert len(participants) == 3
        # Equal split of 300k among 3 = 100k each
        assert all(p.share_amount == 100000 for p in participants)

    async def test_create_cash_out_custom_split(self, db_session: AsyncSession):
        """Create a cash out with custom split."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
        bob = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", balance=0)
        db_session.add_all([john, jane, bob])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Equipment",
            category="equipment",
            line_items_data=[{"description": "Equipment", "quantity": 1, "unit_price": 300000}],
            split_type="custom",
            participant_ids=[john.id, jane.id, bob.id],
            custom_splits={str(john.id): 200000, str(jane.id): 50000, str(bob.id): 50000},
        )

        assert cash_out.total_amount == 300000

        stmt = (
            __import__("sqlalchemy").select(CashOutParticipant)
            .where(CashOutParticipant.cash_out_id == cash_out.id)
            .order_by(CashOutParticipant.member_id)
        )
        result = await db_session.execute(stmt)
        participants = list(result.scalars().all())
        participant_map = {p.member_id: p.share_amount for p in participants}
        assert participant_map[john.id] == 200000
        assert participant_map[jane.id] == 50000
        assert participant_map[bob.id] == 50000

    async def test_close_cash_out_updates_balances(self, db_session: AsyncSession):
        """Closing a cash out updates member balances."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
        bob = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", balance=0)
        db_session.add_all([john, jane, bob])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Court booking",
            category="booking",
            line_items_data=[{"description": "Court booking", "quantity": 1, "unit_price": 300000}],
            split_type="equal",
            participant_ids=[john.id, jane.id, bob.id],
        )

        await service.close(cash_out.id)

        # Refresh members
        await db_session.refresh(john)
        await db_session.refresh(jane)
        await db_session.refresh(bob)

        # John paid 300k, owes 100k, net +200k
        assert john.balance == 200000
        # Jane and Bob each owe 100k
        assert jane.balance == -100000
        assert bob.balance == -100000

        # Cash out status should be closed
        await db_session.refresh(cash_out)
        assert cash_out.status == "closed"
        assert cash_out.closed_at is not None

    async def test_close_cash_out_balance_example(self, db_session: AsyncSession):
        """500k, 5 people, John paid -> John: +400k, others: -100k each."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
        bob = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", balance=0)
        alice = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Alice", balance=0)
        tom = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Tom", balance=0)
        db_session.add_all([john, jane, bob, alice, tom])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Ministop",
            category="ministop",
            line_items_data=[{"description": "Ministop", "quantity": 1, "unit_price": 500000}],
            split_type="equal",
            participant_ids=[john.id, jane.id, bob.id, alice.id, tom.id],
        )

        await service.close(cash_out.id)

        await db_session.refresh(john)
        await db_session.refresh(jane)
        await db_session.refresh(bob)
        await db_session.refresh(alice)
        await db_session.refresh(tom)

        # John paid 500k, owes 100k, net +400k
        assert john.balance == 400000
        # Each of the 4 others owes 100k
        assert jane.balance == -100000
        assert bob.balance == -100000
        assert alice.balance == -100000
        assert tom.balance == -100000

    async def test_cancel_cash_out_reverses_balances(self, db_session: AsyncSession):
        """Canceling a closed cash out reverses balance changes."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=100000)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=-50000)
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Court booking",
            category="booking",
            line_items_data=[{"description": "Court booking", "quantity": 1, "unit_price": 150000}],
            split_type="equal",
            participant_ids=[john.id, jane.id],
        )

        await service.close(cash_out.id)
        await db_session.refresh(john)
        await db_session.refresh(jane)
        assert john.balance == 175000  # 100k + 150k - 75k
        assert jane.balance == -125000  # -50k - 75k

        await service.cancel(cash_out.id)
        await db_session.refresh(john)
        await db_session.refresh(jane)
        # Balances should be back to original
        assert john.balance == 100000
        assert jane.balance == -50000

        await db_session.refresh(cash_out)
        assert cash_out.status == "cancelled"

    async def test_edit_cash_out_before_close(self, db_session: AsyncSession):
        """Edit a cash out before it's closed."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Court booking",
            category="booking",
            line_items_data=[{"description": "Court booking", "quantity": 1, "unit_price": 300000}],
            split_type="equal",
            participant_ids=[john.id, jane.id],
        )

        updated = await service.update(cash_out.id, title="Updated title")
        assert updated.title == "Updated title"
        assert updated.total_amount == 300000

    async def test_edit_cash_out_after_close_raises(self, db_session: AsyncSession):
        """Cannot edit a cash out after it's closed."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Court booking",
            category="booking",
            line_items_data=[{"description": "Court booking", "quantity": 1, "unit_price": 300000}],
            split_type="equal",
            participant_ids=[john.id, jane.id],
        )

        await service.close(cash_out.id)

        with pytest.raises(ValueError, match="Cannot edit"):
            await service.update(cash_out.id, title="New title")

    async def test_delete_cash_out_before_close(self, db_session: AsyncSession):
        """Delete a cash out before it's closed."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Court booking",
            category="booking",
            line_items_data=[{"description": "Court booking", "quantity": 1, "unit_price": 300000}],
            split_type="equal",
            participant_ids=[john.id, jane.id],
        )

        result = await service.delete(cash_out.id)
        assert result is True

        # Verify it's deleted
        stmt = __import__("sqlalchemy").select(CashOut).where(CashOut.id == cash_out.id)
        result = await db_session.execute(stmt)
        assert result.scalar_one_or_none() is None

    async def test_paid_by_must_be_participant(self, db_session: AsyncSession):
        """paid_by must be in the participant list."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
        bob = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", balance=0)
        db_session.add_all([john, jane, bob])
        await db_session.flush()

        service = CashOutService(db_session)
        with pytest.raises(ValueError, match="paid_by must be a participant"):
            await service.create(
                tenant_id=tenant.id,
                created_by=john.id,
                paid_by=john.id,  # John paid but is not in participants
                title="Court booking",
                category="booking",
                line_items_data=[{"description": "Court booking", "quantity": 1, "unit_price": 300000}],
                split_type="equal",
                participant_ids=[jane.id, bob.id],
            )

    async def test_get_cash_out_with_participants(self, db_session: AsyncSession):
        """Get a cash out with its participants."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Court booking",
            category="booking",
            line_items_data=[{"description": "Court booking", "quantity": 1, "unit_price": 300000}],
            split_type="equal",
            participant_ids=[john.id, jane.id],
        )

        result = await service.get_with_participants(cash_out.id)
        assert result is not None
        assert result.title == "Court booking"
        assert len(result.participants) == 2

    async def test_list_cash_outs(self, db_session: AsyncSession):
        """List cash outs with filters."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Court booking",
            category="booking",
            line_items_data=[{"description": "Court booking", "quantity": 1, "unit_price": 300000}],
            split_type="equal",
            participant_ids=[john.id, jane.id],
        )
        await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=jane.id,
            title="Ministop",
            category="ministop",
            line_items_data=[{"description": "Ministop", "quantity": 1, "unit_price": 150000}],
            split_type="equal",
            participant_ids=[john.id, jane.id],
        )

        # List all
        all_cash_outs = await service.list(tenant_id=tenant.id)
        assert len(all_cash_outs) == 2

        # Filter by category
        bookings = await service.list(tenant_id=tenant.id, category="booking")
        assert len(bookings) == 1
        assert bookings[0].title == "Court booking"

        # Filter by status
        open_cash_outs = await service.list(tenant_id=tenant.id, status="open")
        assert len(open_cash_outs) == 2
