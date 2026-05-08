import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.models.payment import PaymentWebhook
from app.models.tenant_member import TenantMember
from app.models.transfer import Transfer
from app.models.user import User
from app.services.payments.service import PaymentService
from app.services.payments.sepay import SePayParser


@pytest.mark.asyncio
class TestPaymentService:
    """Test suite for Payment service with Transfer-based topups."""

    async def test_process_webhook_creates_topup_transfer(
        self,
        db_session,
        tenant,
        member,
    ):
        """Should create a completed topup transfer on webhook."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        payload = {
            "transferAmount": 100000,
            "content": "0123456789",
            "id": "txn_123",
            "transferType": "in",
            "description": "Top up",
        }

        auth_header = f"Apikey {tenant.webhook_secret}"
        webhook = await service.process_webhook(
            tenant.id, "sepay", payload, auth_header=auth_header
        )

        assert webhook.status == "applied"

        # Verify topup transfer was created
        stmt = select(Transfer).where(
            Transfer.tenant_id == tenant.id,
            Transfer.to_member_id == member.id,
            Transfer.from_member_id.is_(None),
        )
        result = await db_session.execute(stmt)
        transfer = result.scalar_one()

        assert transfer.amount == 100000
        assert transfer.status == "completed"
        assert transfer.source == "sepay"

        # Check balance was updated via recalculate
        await db_session.refresh(member)
        assert member.balance == 100000

    async def test_process_webhook_auto_registers_ghost_member(
        self,
        db_session,
        tenant,
    ):
        """Should create ghost member when phone is not recognized."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        payload = {
            "transferAmount": 50000,
            "content": "0998765432",
            "id": "txn_456",
            "transferType": "in",
            "description": "New member payment",
        }

        auth_header = f"Apikey {tenant.webhook_secret}"
        webhook = await service.process_webhook(
            tenant.id, "sepay", payload, auth_header=auth_header
        )

        assert webhook.status == "applied"

        # Verify ghost member was created
        stmt = select(TenantMember).where(
            TenantMember.tenant_id == tenant.id,
            TenantMember.phone == "0998765432",
        )
        result = await db_session.execute(stmt)
        ghost_member = result.scalar_one()

        assert ghost_member.role == "guest"
        assert ghost_member.balance == 50000

    async def test_process_webhook_duplicate_transaction_ignored(
        self,
        db_session,
        tenant,
        member,
    ):
        """Should ignore duplicate webhook transactions."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        payload = {
            "transferAmount": 100000,
            "content": "0123456789",
            "id": "txn_dup",
            "transferType": "in",
            "description": "First",
        }

        auth_header = f"Apikey {tenant.webhook_secret}"
        webhook1 = await service.process_webhook(
            tenant.id, "sepay", payload, auth_header=auth_header
        )
        assert webhook1.status == "applied"

        await db_session.refresh(member)
        first_balance = member.balance

        # Duplicate webhook (same transaction_id) returns the same webhook
        webhook2 = await service.process_webhook(
            tenant.id, "sepay", payload, auth_header=auth_header
        )

        assert webhook2.id == webhook1.id
        assert webhook2.status == "applied"

        # Balance should not change
        await db_session.refresh(member)
        assert member.balance == first_balance

    async def test_record_manual_payment(
        self,
        db_session,
        tenant,
        member,
    ):
        """Should record manual payment as a pending topup transfer."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        transfer = await service.record_manual(
            tenant.id,
            member.id,
            150000,
            "Cash payment",
        )

        assert transfer.amount == 150000
        assert transfer.status == "pending"
        assert transfer.source == "manual"
        assert transfer.to_member_id == member.id
        assert transfer.from_member_id is None
        assert transfer.description == "Cash payment"

        # Balance should NOT be updated yet (pending topup)
        await db_session.refresh(member)
        assert member.balance == 0

    async def test_verify_manual_payment(
        self,
        db_session,
        tenant,
        member,
        admin_member,
    ):
        """Should verify payment, complete transfer, and update member balance."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # Create pending payment
        transfer = await service.record_manual(
            tenant.id,
            member.id,
            200000,
            "Bank transfer",
        )

        # Verify payment
        verified = await service.verify(tenant.id, transfer.id, admin_member.id)

        assert verified.status == "completed"
        assert verified.verified_by == admin_member.id

        # Balance should be updated
        await db_session.refresh(member)
        assert member.balance == 200000

    async def test_reject_manual_payment(
        self,
        db_session,
        tenant,
        member,
        admin_member,
    ):
        """Should reject payment without updating balance."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # Create pending payment
        transfer = await service.record_manual(
            tenant.id,
            member.id,
            200000,
            "Suspicious payment",
        )

        # Reject payment
        rejected = await service.reject(tenant.id, transfer.id, admin_member.id)

        assert rejected.status == "rejected"
        assert rejected.verified_by == admin_member.id

        # Balance should NOT be updated
        await db_session.refresh(member)
        assert member.balance == 0

    async def test_list_payments_filtered_by_source(
        self,
        db_session,
        tenant,
        member,
    ):
        """Should list topup transfers filtered by source."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # Create manual topups
        await service.record_manual(tenant.id, member.id, 100000, "Cash")
        await service.record_manual(tenant.id, member.id, 150000, "Bank")

        # Webhook topup
        await service.process_webhook(
            tenant.id,
            "sepay",
            {
                "transferAmount": 50000,
                "content": member.phone or "0123456789",
                "id": "txn_list",
                "transferType": "in",
                "description": "SePay",
            },
            auth_header=f"Apikey {tenant.webhook_secret}",
        )

        # Filter by manual
        manual_payments, total = await service.list_payments(tenant.id, source="manual")
        assert len(manual_payments) == 2
        assert total == 2
        assert all(p.source == "manual" for p in manual_payments)

        # Filter by sepay
        sepay_payments, total = await service.list_payments(tenant.id, source="sepay")
        assert len(sepay_payments) == 1
        assert sepay_payments[0].source == "sepay"
        assert total == 1

    async def test_list_payments_filtered_by_member(
        self,
        db_session,
        tenant,
        member,
        other_member,
    ):
        """Should list topup transfers filtered by member."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # Create payments for different members
        await service.record_manual(tenant.id, member.id, 100000, "Member1 payment")
        await service.record_manual(tenant.id, other_member.id, 150000, "Member2 payment")

        # Filter by member
        member_payments, total = await service.list_payments(tenant.id, member_id=member.id)
        assert len(member_payments) == 1
        assert member_payments[0].to_member_id == member.id

        other_payments, total = await service.list_payments(tenant.id, member_id=other_member.id)
        assert len(other_payments) == 1
        assert other_payments[0].to_member_id == other_member.id

    async def test_list_payments_filtered_by_status(
        self,
        db_session,
        tenant,
        member,
        admin_member,
    ):
        """Should list topup transfers filtered by status."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        pending = await service.record_manual(tenant.id, member.id, 100000, "Pending payment")
        verified = await service.record_manual(tenant.id, member.id, 150000, "Verified payment")
        await service.verify(tenant.id, verified.id, admin_member.id)

        pending_payments, total = await service.list_payments(tenant.id, status="pending")
        assert len(pending_payments) == 1
        assert pending_payments[0].id == pending.id

        completed_payments, total = await service.list_payments(tenant.id, status="completed")
        assert len(completed_payments) == 1
        assert completed_payments[0].id == verified.id


# Fixtures
@pytest_asyncio.fixture
async def tenant(db_session):
    """Create a test tenant."""
    from app.models.tenant import Tenant

    tenant = Tenant(
        name="Test Club", invite_code="TEST001", webhook_secret="test_secret"  # pragma: allowlist secret
    )
    db_session.add(tenant)
    await db_session.flush()
    return tenant


@pytest_asyncio.fixture
async def member(tenant, db_session):
    """Create a test member with phone."""
    from app.models.tenant_member import TenantMember

    member = TenantMember(
        tenant_id=tenant.id,
        name="Test Member",
        phone="0123456789",
        balance=0,
        role="member",
    )
    db_session.add(member)
    await db_session.flush()
    return member


@pytest_asyncio.fixture
async def other_member(tenant, db_session):
    """Create another test member."""
    from app.models.tenant_member import TenantMember

    member = TenantMember(
        tenant_id=tenant.id,
        name="Other Member",
        phone="0987654321",
        balance=0,
        role="member",
    )
    db_session.add(member)
    await db_session.flush()
    return member


@pytest_asyncio.fixture
async def admin_member(tenant, db_session):
    """Create an admin member."""
    from app.models.tenant_member import TenantMember

    admin = TenantMember(
        tenant_id=tenant.id,
        name="Admin",
        phone="0111222333",
        balance=0,
        role="admin",
    )
    db_session.add(admin)
    await db_session.flush()
    return admin
