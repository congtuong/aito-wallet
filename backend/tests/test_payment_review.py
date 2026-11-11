import uuid
import pytest
import pytest_asyncio
from sqlalchemy import select
from datetime import UTC, datetime

from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.models.user import User
from courtpay.services.payments.service import PaymentService
from courtpay.services.payments.sepay import SePayParser
from courtpay.services.transfers.service import TransferService

@pytest.mark.asyncio
class TestPaymentReview:
    """Test suite for manual payment review flow."""

    async def test_full_review_flow(
        self,
        db_session,
        tenant,
        member,
        receive_member,
    ):
        """Should follow the flow: pending -> progressing -> completed."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # 1. Create a pending transfer (payer is member, receiver is receive_member)
        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=member.id,
            to_id=receive_member.id,
            amount=50000,
            description="Member transfer",
            status="pending",
            settlement_method="bank_transfer"
        )
        assert transfer.status == "pending"

        # 2. Payer requests review
        await service.request_review(tenant.id, transfer.id, member.id)
        assert transfer.status == "progressing"

        # 3. Receiver approves
        await service.approve_payment(tenant.id, transfer.id, receive_member.id)
        assert transfer.status == "completed"
        assert transfer.verified_by == receive_member.id

    async def test_notification_on_request_review(
        self,
        db_session,
        tenant,
        member,
        receive_member,
    ):
        """Should create a notification for the receiver when review is requested."""
        from courtpay.models.notification import Notification

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=member.id,
            to_id=receive_member.id,
            amount=100000,
            status="pending"
        )

        await service.request_review(tenant.id, transfer.id, member.id)

        # Verify notification
        stmt = select(Notification).where(
            Notification.member_id == receive_member.id,
            Notification.type == "transfer_approval",
        )
        result = await db_session.execute(stmt)
        notifications = list(result.scalars().all())

        assert len(notifications) == 1
        assert notifications[0].type == "transfer_approval"
        assert str(member.name) in notifications[0].message
        assert "100,000" in notifications[0].message


    async def test_webhook_matches_progressing_transfer(
        self,
        db_session,
        user,
        tenant,
        member,
        receive_member,
    ):
        """Webhook should match and complete transfers in progressing status."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        # Create a progressing transfer
        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=member.id,
            to_id=receive_member.id,
            amount=75000,
            description="Progressing transfer",
            status="progressing",
            settlement_method="bank_transfer"
        )

        payload = {
            "transferAmount": 75000,
            "content": f"BM{transfer.id.hex.upper()}",
            "id": "txn_webhook_match",
            "transferType": "in",
            "description": "Manual payment match",
        }

        auth_header = f"Apikey {user.webhook_secret}"
        webhook = await service.process_webhook(
            user.id, "sepay", payload, auth_header=auth_header
        )

        assert webhook.status == "matched"
        assert webhook.matched_transfer_id == transfer.id

        await db_session.refresh(transfer)
        assert transfer.status == "completed"

    async def test_approve_authorization(
        self,
        db_session,
        tenant,
        member,
        receive_member,
    ):
        """Only the receiver can approve the review."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=member.id,
            to_id=receive_member.id,
            amount=10000,
            status="progressing"
        )

        # Member (sender) tries to approve
        with pytest.raises(ValueError, match="Only the receiver or an admin can approve"):
            await service.approve_payment(tenant.id, transfer.id, member.id)

    async def test_topup_requires_an_admin_to_approve(
        self,
        db_session,
        tenant,
        member,
    ):
        """A topup has no sender: its payer must not confirm their own cash.

        For a topup ``to_member_id`` *is* the payer, so treating it as the
        receiver let one member request a review and approve it in two calls.
        """
        admin = TenantMember(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            name="Admin",
            role="admin",
            balance=0,
        )
        db_session.add(admin)
        await db_session.flush()

        parser = SePayParser()
        service = PaymentService(db_session, parser)

        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=None,
            to_id=member.id,
            amount=100_000,
            created_by=member.id,
            status="pending",
            settlement_method="bank_transfer",
        )

        await service.request_review(tenant.id, transfer.id, member.id)

        with pytest.raises(ValueError, match="Only an admin can confirm a topup"):
            await service.approve_payment(tenant.id, transfer.id, member.id)

        approved = await service.approve_payment(tenant.id, transfer.id, admin.id)
        assert approved.status == "completed"

    async def test_request_review_authorization(
        self,
        db_session,
        tenant,
        member,
        receive_member,
    ):
        """Only the payer can request review."""
        parser = SePayParser()
        service = PaymentService(db_session, parser)

        transfer = await TransferService(db_session).create(
            tenant_id=tenant.id,
            cash_out_id=None,
            from_id=member.id,
            to_id=receive_member.id,
            amount=10000,
            status="pending"
        )

        # receiver tries to request review
        with pytest.raises(ValueError, match="Only the payer or an admin can request"):
            await service.request_review(tenant.id, transfer.id, receive_member.id)

# Fixtures
@pytest_asyncio.fixture
async def user(db_session):
    """Create a test user with webhook_secret."""
    from courtpay.auth.password import hash_password

    u = User(
        email="review@example.com",
        password_hash=hash_password("Pass123!"),
        name="Review User",
        webhook_secret="secret",  # pragma: allowlist secret
    )
    db_session.add(u)
    await db_session.flush()
    return u

@pytest_asyncio.fixture
async def tenant(db_session):
    from courtpay.models.tenant import Tenant
    t = Tenant(name="Test Tenant", invite_code="REV001")
    db_session.add(t)
    await db_session.flush()
    return t

@pytest_asyncio.fixture
async def member(tenant, db_session):
    m = TenantMember(tenant_id=tenant.id, name="Payer", phone="0111", balance=0, role="member")
    db_session.add(m)
    await db_session.flush()
    return m

@pytest_asyncio.fixture
async def receive_member(tenant, db_session):
    m = TenantMember(tenant_id=tenant.id, name="Receiver", phone="0222", balance=0, role="member")
    db_session.add(m)
    await db_session.flush()
    return m


@pytest_asyncio.fixture(autouse=True)
async def webhook_owner_administers_tenant(tenant, user, db_session):
    """The webhook secret belongs to an account that runs this tenant.

    Settling a debt requires the webhook owner to be the creditor or a
    tenant admin; these tests exercise the admin (treasurer) path.
    """
    db_session.add(
        TenantMember(
            tenant_id=tenant.id,
            user_id=user.id,
            name="Treasurer",
            role="admin",
            balance=0,
        )
    )
    await db_session.flush()
