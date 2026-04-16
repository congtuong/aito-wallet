import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cash_out import CashOut
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.services.cash_outs.service import CashOutService


def _aggregate_shares(cash_out) -> dict[uuid.UUID, int]:
    shares: dict[uuid.UUID, int] = {}
    for line_item in cash_out.line_items:
        for split in line_item.splits:
            shares[split.member_id] = shares.get(split.member_id, 0) + split.share_amount
    return shares


@pytest.mark.asyncio
class TestCashOutService:
    async def test_create_cash_out_with_line_level_splits(self, db_session: AsyncSession):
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
            title="Saturday expenses",
            category="booking",
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [john.id, jane.id, bob.id],
                },
                {
                    "description": "Shuttles",
                    "quantity": 2,
                    "unit_price": 25000,
                    "participant_ids": [john.id, jane.id],
                },
            ],
        )

        assert cash_out.total_amount == 350000
        assert len(cash_out.line_items) == 2
        assert cash_out.line_items[0].amount == 300000
        assert cash_out.line_items[1].amount == 50000

        shares = _aggregate_shares(cash_out)
        assert shares == {
            john.id: 125000,
            jane.id: 125000,
            bob.id: 100000,
        }

    async def test_close_cash_out_updates_balances_from_line_splits(
        self, db_session: AsyncSession
    ):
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
            title="Saturday expenses",
            category="booking",
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [john.id, jane.id, bob.id],
                },
                {
                    "description": "Shuttles",
                    "quantity": 2,
                    "unit_price": 25000,
                    "participant_ids": [john.id, jane.id],
                },
            ],
        )

        await service.close(cash_out.id)

        await db_session.refresh(john)
        await db_session.refresh(jane)
        await db_session.refresh(bob)

        assert john.balance == 225000
        assert jane.balance == -125000
        assert bob.balance == -100000

    async def test_close_cash_out_balance_example(self, db_session: AsyncSession):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        members = [
            TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name=name, balance=0)
            for name in ["John", "Jane", "Bob", "Alice", "Tom"]
        ]
        db_session.add_all(members)
        await db_session.flush()

        john, jane, bob, alice, tom = members
        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Ministop",
            category="ministop",
            line_items_data=[
                {
                    "description": "Snacks",
                    "quantity": 1,
                    "unit_price": 500000,
                    "participant_ids": [m.id for m in members],
                }
            ],
        )

        await service.close(cash_out.id)

        for member in members:
            await db_session.refresh(member)

        assert john.balance == 400000
        assert jane.balance == -100000
        assert bob.balance == -100000
        assert alice.balance == -100000
        assert tom.balance == -100000

    async def test_cancel_cash_out_reverses_balances(self, db_session: AsyncSession):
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
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 150000,
                    "participant_ids": [john.id, jane.id],
                }
            ],
        )

        await service.close(cash_out.id)
        await service.cancel(cash_out.id)

        await db_session.refresh(john)
        await db_session.refresh(jane)
        assert john.balance == 0
        assert jane.balance == 0

    async def test_edit_cash_out_before_close(self, db_session: AsyncSession):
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
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [john.id, jane.id],
                }
            ],
        )

        updated = await service.update(cash_out.id, title="Updated title")
        assert updated.title == "Updated title"
        assert updated.total_amount == 300000

    async def test_edit_cash_out_after_close_raises(self, db_session: AsyncSession):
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
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [john.id, jane.id],
                }
            ],
        )
        await service.close(cash_out.id)

        with pytest.raises(ValueError, match="Cannot edit"):
            await service.update(cash_out.id, title="New title")

    async def test_delete_cash_out_before_close(self, db_session: AsyncSession):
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
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [john.id, jane.id],
                }
            ],
        )

        result = await service.delete(cash_out.id)
        assert result is True

        stmt = select(CashOut).where(CashOut.id == cash_out.id)
        result = await db_session.execute(stmt)
        assert result.scalar_one_or_none() is None

    async def test_create_cash_out_rejects_non_tenant_participant(
        self, db_session: AsyncSession
    ):
        tenant = Tenant(id=uuid.uuid4(), name="Tenant A", invite_code="test123")
        other_tenant = Tenant(id=uuid.uuid4(), name="Tenant B", invite_code="test456")
        db_session.add_all([tenant, other_tenant])
        await db_session.flush()

        john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
        outsider = TenantMember(
            id=uuid.uuid4(), tenant_id=other_tenant.id, name="Outsider", balance=0
        )
        db_session.add_all([john, outsider])
        await db_session.flush()

        service = CashOutService(db_session)
        with pytest.raises(ValueError, match="do not belong to the tenant"):
            await service.create(
                tenant_id=tenant.id,
                created_by=john.id,
                paid_by=john.id,
                title="Court booking",
                category="booking",
                line_items_data=[
                    {
                        "description": "Court booking",
                        "quantity": 1,
                        "unit_price": 300000,
                        "participant_ids": [john.id, outsider.id],
                    }
                ],
            )

    async def test_get_cash_out_with_participants_returns_nested_splits(
        self, db_session: AsyncSession
    ):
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
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [john.id, jane.id],
                }
            ],
        )

        found = await service.get_with_participants(cash_out.id)
        assert found is not None
        assert found.title == "Court booking"
        assert len(found.line_items) == 1
        assert len(found.line_items[0].splits) == 2

    async def test_create_cash_out_with_custom_line_split(self, db_session: AsyncSession):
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
            title="Custom split snack run",
            category="ministop",
            line_items_data=[
                {
                    "description": "Snacks",
                    "quantity": 1,
                    "unit_price": 120000,
                    "split_type": "custom",
                    "participant_ids": [john.id, jane.id, bob.id],
                    "custom_amounts": {
                        str(john.id): 20000,
                        str(jane.id): 40000,
                        str(bob.id): 60000,
                    },
                }
            ],
        )

        shares = _aggregate_shares(cash_out)
        assert shares == {
            john.id: 20000,
            jane.id: 40000,
            bob.id: 60000,
        }

    async def test_update_cash_out_with_percentage_line_split(
        self, db_session: AsyncSession
    ):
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
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [john.id, jane.id, bob.id],
                }
            ],
        )

        updated = await service.update(
            cash_out.id,
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "split_type": "percentage",
                    "participant_ids": [john.id, jane.id, bob.id],
                    "percentages": {
                        str(john.id): 50,
                        str(jane.id): 30,
                        str(bob.id): 20,
                    },
                }
            ],
        )

        shares = _aggregate_shares(updated)
        assert shares == {
            john.id: 150000,
            jane.id: 90000,
            bob.id: 60000,
        }

    async def test_list_cash_outs(self, db_session: AsyncSession):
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
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [john.id, jane.id],
                }
            ],
        )
        await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=jane.id,
            title="Ministop",
            category="ministop",
            line_items_data=[
                {
                    "description": "Ministop",
                    "quantity": 1,
                    "unit_price": 150000,
                    "participant_ids": [john.id, jane.id],
                }
            ],
        )

        all_cash_outs = await service.list(tenant_id=tenant.id)
        assert len(all_cash_outs) == 2

        bookings = await service.list(tenant_id=tenant.id, category="booking")
        assert len(bookings) == 1
        assert bookings[0].title == "Court booking"

        open_cash_outs = await service.list(tenant_id=tenant.id, status="open")
        assert len(open_cash_outs) == 2
