import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out import CashOut, CashOutLineSplit
from courtpay.models.event import Event
from courtpay.models.transfer import Transfer
from courtpay.models.tenant import Tenant
from courtpay.models.tenant_member import TenantMember
from courtpay.services.cash_outs.service import CashOutService
from courtpay.services.transfers.service import TransferService


async def _approve_to_close(service: CashOutService, cash_out):
    """Drive a pending cash-out through its participant majority."""
    current = await service.get_with_participants(cash_out.id)
    for member_id in current.voter_ids:
        current = await service.get_with_participants(cash_out.id)
        if current.status != "pending_approval":
            break
        current = await service.cast_vote(cash_out.id, member_id, "approve")
    return await service.get_with_participants(cash_out.id)


def _aggregate_shares(cash_out) -> dict[uuid.UUID, int]:
    shares: dict[uuid.UUID, int] = {}
    for line_item in cash_out.line_items:
        for split in line_item.splits:
            shares[split.member_id] = (
                shares.get(split.member_id, 0) + split.share_amount
            )
    return shares


@pytest.mark.asyncio
class TestCashOutService:
    async def test_create_cash_out_with_line_level_splits(
        self, db_session: AsyncSession
    ):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

        await _approve_to_close(service, cash_out)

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

        await _approve_to_close(service, cash_out)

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

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

        await _approve_to_close(service, cash_out)
        await service.cancel(cash_out.id)

        await db_session.refresh(john)
        await db_session.refresh(jane)
        assert john.balance == 0
        assert jane.balance == 0

    async def test_edit_cash_out_before_close(self, db_session: AsyncSession):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

    async def test_edit_cash_out_after_close_resyncs_pending_transfers(
        self, db_session: AsyncSession
    ):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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
        await _approve_to_close(service, cash_out)

        updated = await service.update(cash_out.id, title="New title")
        assert updated.title == "New title"

    async def test_delete_cash_out_before_close(self, db_session: AsyncSession):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

    async def test_delete_cash_out_cascades_pending_transfers(
        self, db_session: AsyncSession
    ):
        """Deleting an open cash-out with pending transfers must succeed and
        remove the orphaned transfers (regression: FK used to block delete)."""
        from courtpay.models.transfer import Transfer

        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

        # Close it to create the settlement transfer, then reopen to withdraw
        # it: the pending cash-out still has the (cancelled) transfer rows.
        cash_out = await _approve_to_close(service, cash_out)
        await service.reopen(cash_out.id, john.id)

        stmt = select(Transfer).where(Transfer.cash_out_id == cash_out.id)
        transfers = (await db_session.execute(stmt)).scalars().all()
        assert len(transfers) > 0

        result = await service.delete(cash_out.id)
        assert result is True

        # Cash-out gone
        stmt = select(CashOut).where(CashOut.id == cash_out.id)
        assert (await db_session.execute(stmt)).scalar_one_or_none() is None

        # Orphaned transfers removed too
        stmt = select(Transfer).where(Transfer.cash_out_id == cash_out.id)
        assert (await db_session.execute(stmt)).scalars().all() == []  # noqa: E501

    async def test_create_cash_out_rejects_non_tenant_participant(
        self, db_session: AsyncSession
    ):
        tenant = Tenant(id=uuid.uuid4(), name="Tenant A", invite_code="test123")
        other_tenant = Tenant(id=uuid.uuid4(), name="Tenant B", invite_code="test456")
        db_session.add_all([tenant, other_tenant])
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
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

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

    async def test_create_cash_out_with_custom_line_split(
        self, db_session: AsyncSession
    ):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

    async def test_create_cash_out_with_line_item_discount_reduces_line_amount_but_keeps_gross_split_basis(
        self, db_session: AsyncSession
    ):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Discounted snacks",
            category="ministop",
            line_items_data=[
                {
                    "description": "Snacks",
                    "quantity": 1,
                    "unit_price": 120000,
                    "discount_amount": 20000,
                    "participant_ids": [john.id, jane.id],
                }
            ],
        )

        assert cash_out.line_items[0].discount_amount == 20000
        assert cash_out.line_items[0].amount == 100000
        assert cash_out.total_amount == 100000

        shares = _aggregate_shares(cash_out)
        assert shares == {
            john.id: 50000,
            jane.id: 50000,
        }

    async def test_create_cash_out_with_header_discount_reduces_total_and_net_splits(
        self, db_session: AsyncSession
    ):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
        bob = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", balance=0)
        db_session.add_all([john, jane, bob])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Discounted court bill",
            category="booking",
            discount_amount=50000,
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

        assert cash_out.discount_amount == 50000
        assert cash_out.line_items[0].amount == 300000
        assert cash_out.line_items[1].amount == 50000
        assert cash_out.total_amount == 300000

        shares = _aggregate_shares(cash_out)
        assert sum(shares.values()) == 300000
        assert len(shares) == 3
        assert all(v > 0 for v in shares.values())

    async def test_create_cash_out_rejects_line_discount_above_subtotal(
        self, db_session: AsyncSession
    ):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        db_session.add(john)
        await db_session.flush()

        service = CashOutService(db_session)
        with pytest.raises(ValueError, match="discount"):
            await service.create(
                tenant_id=tenant.id,
                created_by=john.id,
                paid_by=john.id,
                title="Bad discount",
                category="booking",
                line_items_data=[
                    {
                        "description": "Court booking",
                        "quantity": 1,
                        "unit_price": 50000,
                        "discount_amount": 60000,
                        "participant_ids": [john.id],
                    }
                ],
            )

    async def test_create_cash_out_rejects_header_discount_above_remaining_total(
        self, db_session: AsyncSession
    ):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        with pytest.raises(ValueError, match="discount"):
            await service.create(
                tenant_id=tenant.id,
                created_by=john.id,
                paid_by=john.id,
                title="Bad header discount",
                category="booking",
                discount_amount=120000,
                line_items_data=[
                    {
                        "description": "Court booking",
                        "quantity": 1,
                        "unit_price": 100000,
                        "participant_ids": [john.id, jane.id],
                    }
                ],
            )

    async def test_update_cash_out_with_percentage_line_split(
        self, db_session: AsyncSession
    ):
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

        all_cash_outs, total = await service.list(tenant_id=tenant.id)
        assert len(all_cash_outs) == 2
        assert total == 2

        bookings, total = await service.list(tenant_id=tenant.id, category="booking")
        assert len(bookings) == 1
        assert total == 1
        assert bookings[0].title == "Court booking"

        pending, total = await service.list(
            tenant_id=tenant.id, status="pending_approval"
        )
        assert len(pending) == 2
        assert total == 2

    async def test_close_cash_out_creates_one_transfer_per_debtor(
        self, db_session: AsyncSession
    ):
        """Multiple line items for one member collapse into one settlement transfer."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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
                    "quantity": 1,
                    "unit_price": 30000,
                    "participant_ids": [john.id, jane.id, bob.id],
                },
            ],
        )

        await _approve_to_close(service, cash_out)

        transfer_service = TransferService(db_session)
        transfers = await transfer_service.list_for_cash_out(cash_out.id)

        # John paid, so only Jane and Bob owe. Each has two splits but one
        # transfer, summing both line items.
        assert len(transfers) == 2
        by_member = {transfer.from_member_id: transfer for transfer in transfers}
        assert by_member[jane.id].amount == 110000
        assert by_member[bob.id].amount == 110000
        assert by_member[jane.id].to_member_id == john.id
        assert by_member[bob.id].to_member_id == john.id

        for transfer in transfers:
            assert transfer.split_id is None
            assert transfer.cash_out_id == cash_out.id

    @pytest.mark.parametrize("settled_status", ["completed", "partially_paid"])
    async def test_sync_preserves_pending_sibling_of_settled_split(
        self, db_session: AsyncSession, settled_status: str
    ):
        """A partly/fully paid legacy group keeps its unpaid sibling debt."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
        bob = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Bob", balance=0)
        db_session.add_all([john, jane, bob])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Two lines",
            category="booking",
            line_items_data=[
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [john.id, jane.id, bob.id],
                },
                {
                    "description": "Shuttles",
                    "quantity": 1,
                    "unit_price": 150000,
                    "participant_ids": [john.id, jane.id, bob.id],
                },
            ],
        )
        jane_splits = sorted(
            (
                split
                for item in cash_out.line_items
                for split in item.splits
                if split.member_id == jane.id
            ),
            key=lambda split: split.share_amount,
        )
        assert [split.share_amount for split in jane_splits] == [50000, 100000]

        transfer_service = TransferService(db_session)
        paid = await transfer_service.create(
            tenant_id=tenant.id,
            cash_out_id=cash_out.id,
            from_id=jane.id,
            to_id=john.id,
            amount=100000,
            status="completed",
            split_id=jane_splits[1].id,
            recalculate_balances=False,
            log_creation=False,
            notify_debtor=False,
        )
        pending = await transfer_service.create(
            tenant_id=tenant.id,
            cash_out_id=cash_out.id,
            from_id=jane.id,
            to_id=john.id,
            amount=50000,
            status="pending",
            split_id=jane_splits[0].id,
            recalculate_balances=False,
            log_creation=False,
            notify_debtor=False,
        )
        if settled_status == "partially_paid":
            paid.status = "partially_paid"
            paid.paid_amount = 25000
            await db_session.flush()

        await service._sync_settlement_transfers(cash_out)
        await db_session.refresh(paid)
        await db_session.refresh(pending)

        assert paid.status == settled_status
        assert pending.status == "pending"
        assert pending.amount == 50000

    async def test_debtor_transfer_lookup_prefers_active_aggregate(
        self, db_session: AsyncSession
    ):
        """Reopening leaves a cancelled sibling; the live aggregate wins."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Two lines",
            category="booking",
            line_items_data=[
                {
                    "description": "Court",
                    "quantity": 1,
                    "unit_price": 100000,
                    "participant_ids": [john.id, jane.id],
                },
                {
                    "description": "Shuttles",
                    "quantity": 1,
                    "unit_price": 50000,
                    "participant_ids": [john.id, jane.id],
                },
            ],
        )
        await _approve_to_close(service, cash_out)
        await service.reopen(cash_out.id, john.id)

        transfer_service = TransferService(db_session)
        active = await transfer_service.create(
            tenant_id=tenant.id,
            cash_out_id=cash_out.id,
            from_id=jane.id,
            to_id=john.id,
            amount=75000,
            status="pending",
            split_id=None,
            recalculate_balances=False,
            log_creation=False,
            notify_debtor=False,
        )

        chosen = await service._load_transfers_by_debtor(cash_out)
        assert chosen[jane.id].id == active.id

    async def test_editing_a_closed_cash_out_returns_it_to_approval(
        self, db_session: AsyncSession
    ):
        """Editing what people owe re-opens approval and withdraws the debt.

        A closed cash-out has already issued its settlement transfers. New
        terms must be voted on again — the payer cannot unilaterally change
        an amount (or add a participant) and keep the old consent.
        """
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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
            ],
        )

        await _approve_to_close(service, cash_out)

        # Get initial transfers
        transfer_service = TransferService(db_session)
        initial_transfers = await transfer_service.list_for_cash_out(cash_out.id)
        assert len(initial_transfers) == 2

        # Edit the cash out - change amount
        await service.update(
            cash_out.id,
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 450000,  # Increased from 300000
                    "participant_ids": [john.id, jane.id, bob.id],
                },
            ],
        )

        # The old debts are withdrawn and the cash-out waits for fresh votes.
        updated = await service.update(
            cash_out.id,
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 450000,  # Increased from 300000
                    "participant_ids": [john.id, jane.id, bob.id],
                },
            ],
        )

        assert updated.status == "pending_approval"
        assert updated.closed_at is None

        updated_transfers = await transfer_service.list_for_cash_out(cash_out.id)
        assert [t for t in updated_transfers if t.status == "pending"] == []
        assert all(t.status == "cancelled" for t in updated_transfers)

    async def test_completed_transfers_not_modified_when_splits_change(
        self, db_session: AsyncSession
    ):
        """Test that completed transfers are not modified when splits change."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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
            ],
        )

        await _approve_to_close(service, cash_out)

        # Get transfers and complete one of them
        transfer_service = TransferService(db_session)
        transfers = await transfer_service.list_for_cash_out(cash_out.id)
        assert len(transfers) == 2

        # Complete jane's transfer
        jane_transfer = next(t for t in transfers if t.from_member_id == jane.id)
        completed_transfer = await transfer_service.complete(jane_transfer.id)

        # Edit the cash out - change amount
        with pytest.raises(
            ValueError,
            match="Cannot change line items or discount after any settlement has completed",
        ):
            await service.update(
                cash_out.id,
                line_items_data=[
                    {
                        "description": "Court booking",
                        "quantity": 1,
                        "unit_price": 450000,  # Increased from 300000
                        "participant_ids": [john.id, jane.id, bob.id],
                    },
                ],
            )

        # Refresh completed transfer - should stay unchanged
        await db_session.refresh(completed_transfer)
        assert completed_transfer.status == "completed"
        assert completed_transfer.amount == 100000
        assert completed_transfer.completed_at is not None

        transfers = await transfer_service.list_for_cash_out(cash_out.id)
        bob_transfer = next(
            t for t in transfers if t.from_member_id == bob.id and t.status == "pending"
        )
        await db_session.refresh(bob_transfer)
        assert bob_transfer.amount == 100000

    async def test_paid_by_change_requires_fresh_approval(
        self, db_session: AsyncSession
    ):
        """Changing the payer on a closed cash-out withdraws the old debts.

        The new payer is a different creditor for the same money, so the
        participants have to approve the new terms before anyone owes it.
        """
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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
            ],
        )

        await _approve_to_close(service, cash_out)

        # Get initial transfers - they should go to john
        transfer_service = TransferService(db_session)
        initial_transfers = await transfer_service.list_for_cash_out(cash_out.id)
        assert len(initial_transfers) == 2
        for transfer in initial_transfers:
            assert transfer.to_member_id == john.id

        # Change paid_by to jane
        updated = await service.update(cash_out.id, paid_by=jane.id)

        assert updated.status == "pending_approval"
        # The old debts to john are withdrawn; nothing is owed until the
        # participants approve the change.
        transfers = await transfer_service.list_for_cash_out(cash_out.id)
        assert [t for t in transfers if t.status == "pending"] == []
        assert all(t.status == "cancelled" for t in transfers)

    async def test_split_deletion_withdraws_debts_and_reopens(
        self, db_session: AsyncSession
    ):
        """Removing a participant withdraws the debts and re-opens approval."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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
            ],
        )

        await _approve_to_close(service, cash_out)

        # Get initial transfers
        transfer_service = TransferService(db_session)
        initial_transfers = await transfer_service.list_for_cash_out(cash_out.id)
        assert len(initial_transfers) == 2

        # Get bob's transfer
        bob_transfer = next(t for t in initial_transfers if t.from_member_id == bob.id)

        # Edit cash out to remove bob from participants
        updated = await service.update(
            cash_out.id,
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [john.id, jane.id],  # bob removed
                },
            ],
        )

        # Every debt from the old terms is withdrawn and the cash-out goes
        # back to approval: removing a participant is a new agreement.
        assert updated.status == "pending_approval"
        updated_transfers = await transfer_service.list_for_cash_out(cash_out.id)
        assert [t for t in updated_transfers if t.status == "pending"] == []
        assert all(t.status == "cancelled" for t in updated_transfers)

        await db_session.refresh(bob_transfer)
        assert bob_transfer.status == "cancelled"

    async def test_paid_by_member_can_edit_cash_out(self, db_session: AsyncSession):
        """Test that the member who paid for the cash out can edit it."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

        # John (who paid) should be able to edit
        await service.check_can_edit(cash_out, john.id)

    async def test_creator_can_edit_cash_out_without_being_payer(
        self, db_session: AsyncSession
    ):
        """The member who created the invoice can edit it even if someone else paid."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        creator = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Creator", balance=0
        )
        payer = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Payer", balance=0
        )
        db_session.add_all([creator, payer])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=creator.id,
            paid_by=payer.id,
            title="Creator-owned invoice",
            category="booking",
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [creator.id, payer.id],
                }
            ],
        )

        await service.check_can_edit(cash_out, creator.id)

    async def test_event_host_can_edit_converted_invoice(
        self, db_session: AsyncSession
    ):
        """The linked event host can edit the invoice even when another person created it."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        host = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Host", balance=0
        )
        creator = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Creator", balance=0
        )
        db_session.add_all([host, creator])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=creator.id,
            paid_by=creator.id,
            title="Event invoice",
            category="booking",
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 300000,
                    "participant_ids": [creator.id],
                }
            ],
        )
        db_session.add(
            Event(
                tenant_id=tenant.id,
                title="Linked event",
                status="converted",
                created_by_member_id=host.id,
                cash_out_id=cash_out.id,
            )
        )
        await db_session.flush()

        await service.check_can_edit(cash_out, host.id)

    async def test_non_owner_non_admin_cannot_edit_cash_out(
        self, db_session: AsyncSession
    ):
        """Test that a non-owner, non-admin member cannot edit someone else's cash out."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

        # Jane (who didn't pay and is not admin) should not be able to edit
        with pytest.raises(ValueError, match="not authorized to edit"):
            await service.check_can_edit(cash_out, jane.id)

    async def test_admin_can_edit_any_cash_out(self, db_session: AsyncSession):
        """Test that an admin can edit any cash out in the tenant."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0, role="admin"
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=jane.id,
            paid_by=jane.id,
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

        # John (admin) should be able to edit Jane's cash out
        await service.check_can_edit(cash_out, john.id)

    async def test_owner_can_edit_any_cash_out(self, db_session: AsyncSession):
        """Test that an owner can edit any cash out in the tenant."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0, role="owner"
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
        db_session.add_all([john, jane])
        await db_session.flush()

        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=jane.id,
            paid_by=jane.id,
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

        # John (owner) should be able to edit Jane's cash out
        await service.check_can_edit(cash_out, john.id)

    async def test_transfer_ownership(self, db_session: AsyncSession):
        """Test transferring cash out ownership to another member."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

        # Transfer ownership from John to Jane
        updated = await service.transfer_ownership(cash_out.id, john.id, jane.id)

        assert updated.paid_by == jane.id
        await db_session.refresh(cash_out)
        assert cash_out.paid_by == jane.id

    async def test_transfer_ownership_syncs_settlement_transfers(
        self, db_session: AsyncSession
    ):
        """Test that transferring ownership syncs settlement transfers."""
        tenant = Tenant(id=uuid.uuid4(), name="Test Tenant", invite_code="test123")
        db_session.add(tenant)
        await db_session.flush()

        john = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0
        )
        jane = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0
        )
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

        await _approve_to_close(service, cash_out)

        # Get initial transfers - they should go to john
        transfer_service = TransferService(db_session)
        initial_transfers = await transfer_service.list_for_cash_out(cash_out.id)
        assert len(initial_transfers) == 2
        for transfer in initial_transfers:
            assert transfer.to_member_id == john.id

        # Transfer ownership to jane
        await service.transfer_ownership(cash_out.id, john.id, jane.id)

        # Transfers should now go to jane
        transfers = await transfer_service.list_for_cash_out(cash_out.id)
        pending_transfers = [t for t in transfers if t.status == "pending"]
        assert len(pending_transfers) == 2
        for transfer in pending_transfers:
            assert transfer.to_member_id == jane.id


# --- Phase 01 (domain consolidation): validate + reopen ---

# Backend had no dry-run split validation and no way to reopen a closed
# cash out. Both existed only inside MCP, on top of MCP's own drifted
# ORM. These tests pin the backend-owned behaviour.


@pytest.mark.asyncio
async def test_validate_returns_computed_total_without_writing(
    db_session: AsyncSession,
):
    """A dry run computes the total and shares but creates nothing."""
    tenant = Tenant(id=uuid.uuid4(), name="T", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()
    john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
    jane = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Jane", balance=0)
    db_session.add_all([john, jane])
    await db_session.flush()

    service = CashOutService(db_session)
    result = await service.validate(
        tenant_id=tenant.id,
        paid_by=john.id,
        line_items_data=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 300000,
                "participant_ids": [john.id, jane.id],
            }
        ],
    )

    assert result["valid"] is True
    assert result["computed_total"] == 300000
    assert result["errors"] == []
    assert len(result["line_items"]) == 1
    shares = {
        s["member_id"]: s["share_amount"] for s in result["line_items"][0]["shares"]
    }
    assert shares == {john.id: 150000, jane.id: 150000}

    # Nothing was written.
    from sqlalchemy import select as sa_select

    from courtpay.models.cash_out import CashOut

    count = (
        (
            await db_session.execute(
                sa_select(CashOut).where(CashOut.tenant_id == tenant.id)
            )
        )
        .scalars()
        .all()
    )
    assert count == []


@pytest.mark.asyncio
async def test_validate_collects_every_error(db_session: AsyncSession):
    """All problems are reported at once, not just the first."""
    tenant = Tenant(id=uuid.uuid4(), name="T", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()
    john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
    db_session.add(john)
    await db_session.flush()

    service = CashOutService(db_session)
    result = await service.validate(
        tenant_id=tenant.id,
        paid_by=john.id,
        line_items_data=[
            {
                "description": "Bad price",
                "quantity": 1,
                "unit_price": 0,
                "participant_ids": [john.id],
            },
            {
                "description": "Bad quantity",
                "quantity": 0,
                "unit_price": 1000,
                "participant_ids": [john.id],
            },
        ],
    )

    assert result["valid"] is False
    assert len(result["errors"]) == 2
    assert any("unit_price" in err for err in result["errors"])
    assert any("quantity" in err for err in result["errors"])


@pytest.mark.asyncio
async def test_validate_rejects_member_outside_tenant(db_session: AsyncSession):
    """A participant from another tenant is an error, not a share."""
    tenant = Tenant(id=uuid.uuid4(), name="T", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()
    john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
    outsider = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="Out", balance=0)
    other_tenant = Tenant(id=uuid.uuid4(), name="Other", invite_code="other123")
    db_session.add_all([john, other_tenant])
    await db_session.flush()
    outsider.tenant_id = other_tenant.id
    db_session.add(outsider)
    await db_session.flush()

    service = CashOutService(db_session)
    result = await service.validate(
        tenant_id=tenant.id,
        paid_by=john.id,
        line_items_data=[
            {
                "description": "Court",
                "quantity": 1,
                "unit_price": 1000,
                "participant_ids": [john.id, outsider.id],
            }
        ],
    )

    assert result["valid"] is False
    assert any("do not belong to the tenant" in err for err in result["errors"])


@pytest.mark.asyncio
async def test_validate_requires_a_line_item(db_session: AsyncSession):
    """An empty draft is invalid."""
    tenant = Tenant(id=uuid.uuid4(), name="T", invite_code="test123")
    db_session.add(tenant)
    await db_session.flush()
    john = TenantMember(id=uuid.uuid4(), tenant_id=tenant.id, name="John", balance=0)
    db_session.add(john)
    await db_session.flush()

    service = CashOutService(db_session)
    result = await service.validate(
        tenant_id=tenant.id, paid_by=john.id, line_items_data=[]
    )

    assert result["valid"] is False
    assert result["errors"] == ["At least one line item is required"]


@pytest.mark.asyncio
async def test_reopen_withdraws_settlement_transfers(db_session: AsyncSession):
    """Reopening a closed cash out cancels its pending transfers."""
    tenant = Tenant(id=uuid.uuid4(), name="T", invite_code="test123")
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
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 100000,
                "participant_ids": [john.id, jane.id],
            }
        ],
    )
    await _approve_to_close(service, cash_out)

    transfer_service = TransferService(db_session)
    transfers = await transfer_service.list_for_cash_out(cash_out.id)
    assert len(transfers) == 1
    assert transfers[0].status == "pending"

    reopened = await service.reopen(cash_out.id, john.id)

    assert reopened.status == "pending_approval"
    assert reopened.closed_at is None

    transfers = await transfer_service.list_for_cash_out(cash_out.id)
    assert transfers[0].status == "cancelled"


@pytest.mark.asyncio
async def test_reopen_refuses_completed_settlement(db_session: AsyncSession):
    """A settled transfer means the money moved — no reopening."""
    tenant = Tenant(id=uuid.uuid4(), name="T", invite_code="test123")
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
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 100000,
                "participant_ids": [john.id, jane.id],
            }
        ],
    )
    await _approve_to_close(service, cash_out)

    transfer_service = TransferService(db_session)
    transfers = await transfer_service.list_for_cash_out(cash_out.id)
    transfers[0].status = "completed"
    transfers[0].paid_amount = transfers[0].amount
    await db_session.flush()

    with pytest.raises(ValueError, match="completed or partially paid"):
        await service.reopen(cash_out.id, john.id)


@pytest.mark.asyncio
async def test_reopen_refuses_unrelated_member(db_session: AsyncSession):
    """Only the creator, the payer, or an admin may reopen."""
    tenant = Tenant(id=uuid.uuid4(), name="T", invite_code="test123")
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
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 100000,
                "participant_ids": [john.id, jane.id],
            }
        ],
    )
    await _approve_to_close(service, cash_out)

    with pytest.raises(ValueError, match="Access denied"):
        await service.reopen(cash_out.id, bob.id)


@pytest.mark.asyncio
async def test_reopen_refuses_open_cash_out(db_session: AsyncSession):
    """An open cash out is already open — reopening is a no-op error."""
    tenant = Tenant(id=uuid.uuid4(), name="T", invite_code="test123")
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
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 100000,
                "participant_ids": [john.id, jane.id],
            }
        ],
    )
    assert cash_out.status == "pending_approval"

    with pytest.raises(ValueError, match="Can only reopen closed or cancelled"):
        await service.reopen(cash_out.id, john.id)


@pytest.mark.asyncio
async def test_reopen_then_close_restores_the_debt(db_session: AsyncSession):
    """Re-closing a reopened cash out creates the transfers again."""
    tenant = Tenant(id=uuid.uuid4(), name="T", invite_code="test123")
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
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 100000,
                "participant_ids": [john.id, jane.id],
            }
        ],
    )
    await _approve_to_close(service, cash_out)
    await service.reopen(cash_out.id, john.id)
    await _approve_to_close(service, cash_out)

    transfer_service = TransferService(db_session)
    transfers = await transfer_service.list_for_cash_out(cash_out.id)
    active = [t for t in transfers if t.status == "pending"]
    assert len(active) == 1
    assert active[0].from_member_id == jane.id
    assert active[0].to_member_id == john.id


@pytest.mark.asyncio
async def test_reopen_route_returns_403_for_unrelated_member(db_session):
    """The route surfaces an authorization failure as 403, not 400."""
    from httpx import ASGITransport, AsyncClient

    from courtpay.database import get_db
    from courtpay.main import app
    from courtpay.shared.dependencies import get_tenant_member

    tenant = Tenant(id=uuid.uuid4(), name="T", invite_code="test123")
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
        title="Court",
        category="booking",
        line_items_data=[
            {
                "description": "Court booking",
                "quantity": 1,
                "unit_price": 100000,
                "participant_ids": [john.id, jane.id],
            }
        ],
    )
    await _approve_to_close(service, cash_out)

    async def override_get_db():
        yield db_session

    async def override_get_tenant_member():
        return bob

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_tenant_member] = override_get_tenant_member

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                f"/api/tenants/{tenant.id}/cash-outs/{cash_out.id}/reopen"
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403
    assert "Access denied" in response.json()["detail"]


@pytest.mark.asyncio
class TestFractionalQuantity:
    async def _group(self, db_session):
        tenant = Tenant(
            id=uuid.uuid4(), name="Fraction", invite_code=f"fr-{uuid.uuid4().hex[:8]}"
        )
        db_session.add(tenant)
        await db_session.flush()
        payer = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Payer", balance=0
        )
        other = TenantMember(
            id=uuid.uuid4(), tenant_id=tenant.id, name="Other", balance=0
        )
        db_session.add_all([payer, other])
        await db_session.flush()
        return tenant, payer, other

    async def test_accepts_fractional_quantity(self, db_session: AsyncSession):
        from decimal import Decimal

        tenant, payer, other = await self._group(db_session)
        cash_out = await CashOutService(db_session).create(
            tenant_id=tenant.id,
            created_by=payer.id,
            paid_by=payer.id,
            title="Shuttles",
            category="equipment",
            line_items_data=[
                {
                    "description": "Shuttles",
                    "quantity": 1.5,
                    "unit_price": 10_000,
                    "discount_amount": 0,
                    "participant_ids": [payer.id, other.id],
                }
            ],
        )
        line = cash_out.line_items[0]
        assert line.quantity == Decimal("1.5")
        assert line.amount == 15_000

    async def test_rounds_fractional_subtotal_half_up(self, db_session: AsyncSession):
        tenant, payer, other = await self._group(db_session)
        cash_out = await CashOutService(db_session).create(
            tenant_id=tenant.id,
            created_by=payer.id,
            paid_by=payer.id,
            title="Half unit",
            category="other",
            line_items_data=[
                {
                    "description": "Half unit",
                    "quantity": 0.5,
                    "unit_price": 3,
                    "discount_amount": 0,
                    "participant_ids": [payer.id, other.id],
                }
            ],
        )
        assert cash_out.line_items[0].amount == 2

    async def test_rounds_100_point_5_half_up_like_the_browser(
        self, db_session: AsyncSession
    ):
        """1.005 × 100 must be 101 in both layers (JS 1.005*100 is 100.4999...)."""
        tenant, payer, other = await self._group(db_session)
        cash_out = await CashOutService(db_session).create(
            tenant_id=tenant.id,
            created_by=payer.id,
            paid_by=payer.id,
            title="Half-up",
            category="other",
            line_items_data=[
                {
                    "description": "Half-up",
                    "quantity": 1.005,
                    "unit_price": 100,
                    "discount_amount": 0,
                    "participant_ids": [payer.id, other.id],
                }
            ],
        )
        assert cash_out.line_items[0].amount == 101

    async def test_rejects_more_than_three_decimals(self, db_session: AsyncSession):
        tenant, payer, other = await self._group(db_session)
        with pytest.raises(ValueError, match="3 decimal places"):
            await CashOutService(db_session).create(
                tenant_id=tenant.id,
                created_by=payer.id,
                paid_by=payer.id,
                title="Too precise",
                category="other",
                line_items_data=[
                    {
                        "description": "Too precise",
                        "quantity": 1.2345,
                        "unit_price": 10_000,
                        "discount_amount": 0,
                        "participant_ids": [payer.id, other.id],
                    }
                ],
            )


# --- Slot-weighted equal splits ---------------------------------------------

# A participant can occupy more than one equal share of a line: a player
# who brings a friend counts as two slots. The shares still have to sum to
# the line subtotal, and the DB rows have to remember the weights so an
# edit or a discount redraw can reproduce them.


@pytest.mark.asyncio
class TestSlotWeightedEqualSplit:
    async def _group(self, db_session: AsyncSession, count: int = 4):
        tenant = Tenant(
            id=uuid.uuid4(), name="Slots", invite_code=f"sl-{uuid.uuid4().hex[:8]}"
        )
        db_session.add(tenant)
        await db_session.flush()
        members = [
            TenantMember(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                name=f"Member {index}",
                balance=0,
            )
            for index in range(count)
        ]
        db_session.add_all(members)
        await db_session.flush()
        return tenant, members

    async def test_persists_slot_counts_and_weighted_shares(
        self, db_session: AsyncSession
    ):
        tenant, (john, jane, bob, alice) = await self._group(db_session)
        cash_out = await CashOutService(db_session).create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Court with a guest",
            category="booking",
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 1001,
                    "participant_ids": [john.id, jane.id, bob.id, alice.id],
                    "participant_slots": {str(john.id): 2},
                }
            ],
        )

        splits = {split.member_id: split for split in cash_out.line_items[0].splits}
        assert {
            member_id: split.slot_count for member_id, split in splits.items()
        } == {john.id: 2, jane.id: 1, bob.id: 1, alice.id: 1}
        assert {
            member_id: split.share_amount for member_id, split in splits.items()
        } == {john.id: 401, jane.id: 200, bob.id: 200, alice.id: 200}
        assert cash_out.total_amount == 1001
        assert sum(_aggregate_shares(cash_out).values()) == 1001

    async def test_all_one_slots_match_the_plain_equal_split(
        self, db_session: AsyncSession
    ):
        tenant, (john, jane, bob) = await self._group(db_session, 3)
        service = CashOutService(db_session)
        base_line = {
            "description": "Shuttles",
            "quantity": 1,
            "unit_price": 100_000,
            "participant_ids": [john.id, jane.id, bob.id],
        }

        plain = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Plain",
            category="equipment",
            line_items_data=[dict(base_line)],
        )
        with_slots = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Explicit one slot each",
            category="equipment",
            line_items_data=[
                {
                    **base_line,
                    "participant_slots": {
                        str(member.id): 1 for member in (john, jane, bob)
                    },
                }
            ],
        )

        assert _aggregate_shares(with_slots) == _aggregate_shares(plain)
        assert _aggregate_shares(plain) == {
            john.id: 33334,
            jane.id: 33333,
            bob.id: 33333,
        }
        assert all(
            split.slot_count == 1
            for line_item in with_slots.line_items
            for split in line_item.splits
        )

    @pytest.mark.parametrize(
        ("case", "message"),
        [
            ("zero", "between 1 and 1000"),
            ("outsider", "non-participant"),
            ("over-cap", "cannot exceed"),
            ("on-custom", "only supported for equal splits"),
        ],
    )
    async def test_rejects_invalid_slots(
        self, db_session: AsyncSession, case: str, message: str
    ):
        tenant, (john, jane) = await self._group(db_session, 2)
        payload: dict = {
            "description": "Snacks",
            "quantity": 1,
            "unit_price": 1000,
            "participant_ids": [john.id, jane.id],
        }
        if case == "on-custom":
            payload["split_type"] = "custom"
            payload["custom_amounts"] = {str(john.id): 400, str(jane.id): 600}
        payload["participant_slots"] = {
            "zero": {str(john.id): 0},
            "outsider": {str(uuid.uuid4()): 2},
            "over-cap": {str(john.id): 600, str(jane.id): 600},
            "on-custom": {str(john.id): 2},
        }[case]

        with pytest.raises(ValueError, match=message):
            await CashOutService(db_session).create(
                tenant_id=tenant.id,
                created_by=john.id,
                paid_by=john.id,
                title="Invalid slots",
                category="ministop",
                line_items_data=[payload],
            )

    async def test_line_and_cash_out_discounts_still_sum_with_slots(
        self, db_session: AsyncSession
    ):
        tenant, (john, jane, bob) = await self._group(db_session, 3)
        cash_out = await CashOutService(db_session).create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Discounted court",
            category="booking",
            discount_amount=100,
            line_items_data=[
                {
                    "description": "Court and shuttles",
                    "quantity": 1,
                    "unit_price": 1001,
                    "discount_amount": 1,
                    "participant_ids": [john.id, jane.id, bob.id],
                    "participant_slots": {str(john.id): 2},
                }
            ],
        )

        assert cash_out.total_amount == 900
        shares = _aggregate_shares(cash_out)
        assert sum(shares.values()) == 900
        assert all(amount >= 0 for amount in shares.values())

    async def test_validate_reports_slot_weighted_shares(
        self, db_session: AsyncSession
    ):
        tenant, (john, jane, bob, alice) = await self._group(db_session)
        result = await CashOutService(db_session).validate(
            tenant_id=tenant.id,
            paid_by=john.id,
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 1001,
                    "participant_ids": [john.id, jane.id, bob.id, alice.id],
                    "participant_slots": {str(john.id): 2},
                }
            ],
        )

        assert result["valid"] is True
        shares = {
            share["member_id"]: share["share_amount"]
            for share in result["line_items"][0]["shares"]
        }
        assert shares == {john.id: 401, jane.id: 200, bob.id: 200, alice.id: 200}

    async def test_discount_change_preserves_slot_weights(
        self, db_session: AsyncSession
    ):
        tenant, (john, jane, bob) = await self._group(db_session, 3)
        service = CashOutService(db_session)
        cash_out = await service.create(
            tenant_id=tenant.id,
            created_by=john.id,
            paid_by=john.id,
            title="Court with a guest",
            category="booking",
            line_items_data=[
                {
                    "description": "Court booking",
                    "quantity": 1,
                    "unit_price": 1001,
                    "participant_ids": [john.id, jane.id, bob.id],
                    "participant_slots": {str(john.id): 2},
                }
            ],
        )

        updated = await service.update(cash_out.id, discount_amount=101)

        assert updated.total_amount == 900
        assert sum(_aggregate_shares(updated).values()) == 900
        splits = {split.member_id: split for split in updated.line_items[0].splits}
        assert splits[john.id].slot_count == 2
        assert splits[jane.id].slot_count == 1
