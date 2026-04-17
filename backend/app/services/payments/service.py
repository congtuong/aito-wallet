"""Payment service for processing payments and managing member balances."""

import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.bank_transfer_request import BankTransferRequest
from app.models.payment import Payment
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.payments.bankqr import build_transfer_content, build_vietqr_payload
from app.services.payments.protocols import PaymentParser
from app.shared.repository import SQLAlchemyRepository


class PaymentService:
    """Service for processing payments and managing balances.

    Depends on PaymentParser protocol for webhook parsing,
    allowing different payment providers to be injected.
    """

    def __init__(self, db: AsyncSession, parser: PaymentParser) -> None:
        """Initialize payment service.

        Args:
            db: Database session
            parser: Payment parser implementing PaymentParser protocol
        """
        self.db = db
        self.parser = parser
        self.payment_repo = SQLAlchemyRepository(Payment, db)
        self.member_repo = SQLAlchemyRepository(TenantMember, db)
        self.user_repo = SQLAlchemyRepository(User, db)
        self.bank_transfer_request_repo = SQLAlchemyRepository(BankTransferRequest, db)

    async def process_webhook(
        self,
        tenant_id: uuid.UUID,
        provider: str,
        payload: dict,
        auth_header: str | None = None,
    ) -> Payment:
        """Process payment webhook from payment provider.

        Creates a payment record and updates member balance.
        If phone is not recognized, creates a ghost member (role=guest).

        Args:
            tenant_id: Tenant ID
            provider: Payment provider name (e.g., "sepay")
            payload: Raw webhook payload
            auth_header: Authentication header from provider

        Returns:
            Created or duplicate Payment record

        Raises:
            ValueError: If validation fails or payload is invalid
        """
        # Get tenant secret for validation
        from app.models.tenant import Tenant
        stmt = select(Tenant).where(Tenant.id == tenant_id)
        result = await self.db.execute(stmt)
        tenant = result.scalar_one_or_none()
        
        if not tenant:
            raise ValueError("Tenant not found")

        # Validate authenticity
        # Inject auth_header into payload copy for the parser's validate method
        validate_payload = payload.copy()
        if auth_header:
            validate_payload["auth_header"] = auth_header

        if not self.parser.validate(validate_payload, tenant.webhook_secret):
            raise ValueError("Invalid authentication")

        # Parse payload
        parsed = self.parser.parse(payload)

        # Check for duplicate transaction
        existing = await self._find_by_transaction_id(
            tenant_id,
            parsed.transaction_id,
        )
        if existing:
            existing.status = "duplicate"
            await self.db.flush()
            return existing

        # Find or create member
        member = await self._find_or_create_member(
            tenant_id,
            parsed.phone,
        )

        # Create payment (serialize payload as JSON string for SQLite compatibility)
        payment = await self.payment_repo.create(
            tenant_id=tenant_id,
            member_id=member.id,
            amount=parsed.amount,
            source=provider,
            status="verified",  # Webhook payments are auto-verified
            transaction_id=parsed.transaction_id,
            provider=provider,
            raw_payload=json.dumps(payload) if payload else None,
            description=parsed.description,
        )

        # Update member balance
        member.balance += parsed.amount
        await self.db.flush()

        return payment

    async def record_manual(
        self,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID,
        amount: int,
        description: str | None = None,
    ) -> Payment:
        """Record a manual payment (pending verification).

        Args:
            tenant_id: Tenant ID
            member_id: Member ID
            amount: Payment amount
            description: Optional description

        Returns:
            Created Payment in pending status
        """
        return await self.payment_repo.create(
            tenant_id=tenant_id,
            member_id=member_id,
            amount=amount,
            source="manual",
            status="pending",
            description=description,
        )

    async def verify(
        self,
        payment_id: uuid.UUID,
        verifier_member_id: uuid.UUID,
    ) -> Payment:
        """Verify a pending payment and update member balance.

        Args:
            payment_id: Payment ID to verify
            verifier_member_id: ID of member verifying the payment

        Returns:
            Updated Payment with status=verified

        Raises:
            ValueError: If payment not found or already processed
        """
        payment = await self.payment_repo.get_by_id(payment_id)
        if not payment:
            raise ValueError("Payment not found")
        if payment.status != "pending":
            raise ValueError(f"Cannot verify payment with status: {payment.status}")

        # Update payment
        payment = await self.payment_repo.update(
            payment_id,
            status="verified",
            verified_by=verifier_member_id,
        )

        # Update member balance
        member = await self.member_repo.get_by_id(payment.member_id)
        if member:
            member.balance += payment.amount
            await self.db.flush()

        return payment

    async def reject(
        self,
        payment_id: uuid.UUID,
        verifier_member_id: uuid.UUID,
    ) -> Payment:
        """Reject a pending payment without updating balance.

        Args:
            payment_id: Payment ID to reject
            verifier_member_id: ID of member rejecting the payment

        Returns:
            Updated Payment with status=rejected

        Raises:
            ValueError: If payment not found or already processed
        """
        payment = await self.payment_repo.get_by_id(payment_id)
        if not payment:
            raise ValueError("Payment not found")
        if payment.status != "pending":
            raise ValueError(f"Cannot reject payment with status: {payment.status}")

        # Update payment (no balance change)
        return await self.payment_repo.update(
            payment_id,
            status="rejected",
            verified_by=verifier_member_id,
        )

    async def list_payments(
        self,
        tenant_id: uuid.UUID,
        *,
        source: str | None = None,
        status: str | None = None,
        member_id: uuid.UUID | None = None,
    ) -> list[Payment]:
        """List payments with optional filtering.

        Args:
            tenant_id: Tenant ID
            source: Optional filter by payment source
            member_id: Optional filter by member

        Returns:
            List of Payment records
        """
        filters = {"tenant_id": tenant_id}
        if source:
            filters["source"] = source
        if status:
            filters["status"] = status
        if member_id:
            filters["member_id"] = member_id

        return await self.payment_repo.get_all(**filters)

    async def create_bank_transfer_request(
        self,
        tenant_id: uuid.UUID,
        payer_member_id: uuid.UUID,
        receiver_member_id: uuid.UUID,
        amount: int,
        description: str | None = None,
    ) -> tuple[BankTransferRequest, User, str]:
        if amount <= 0:
            raise ValueError("Amount must be greater than 0")

        receiver_member = await self.member_repo.get_by_id(receiver_member_id)
        if not receiver_member or receiver_member.tenant_id != tenant_id:
            raise LookupError("Receiver member not found")

        if receiver_member.user_id is None:
            raise ValueError("Receiver member does not have a linked user account")

        receiver_user = await self.user_repo.get_by_id(receiver_member.user_id)
        if receiver_user is None:
            raise LookupError("Receiver user not found")

        if not all(
            [
                receiver_user.bank_bin,
                receiver_user.bank_account_number,
                receiver_user.bank_account_name,
            ]
        ):
            raise ValueError("Receiver member has not configured bank transfer")

        request_id = uuid.uuid4()
        normalized_description = description.strip() if description and description.strip() else None
        transfer_content = build_transfer_content(request_id)
        transfer_request = await self.bank_transfer_request_repo.create(
            id=request_id,
            tenant_id=tenant_id,
            payer_member_id=payer_member_id,
            receiver_member_id=receiver_member_id,
            amount=amount,
            description=normalized_description,
            transfer_content=transfer_content,
            status="pending",
        )
        qr_payload = build_vietqr_payload(
            receiver_user.bank_bin,
            receiver_user.bank_account_number,
            amount,
            transfer_content,
        )
        return transfer_request, receiver_user, qr_payload

    async def _find_by_transaction_id(
        self,
        tenant_id: uuid.UUID,
        transaction_id: str | None,
    ) -> Payment | None:
        """Find payment by transaction ID.

        Args:
            tenant_id: Tenant ID
            transaction_id: Transaction ID to search

        Returns:
            Payment if found, None otherwise
        """
        if not transaction_id:
            return None

        stmt = select(Payment).where(
            Payment.tenant_id == tenant_id,
            Payment.transaction_id == transaction_id,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def _find_or_create_member(
        self,
        tenant_id: uuid.UUID,
        phone: str | None,
    ) -> TenantMember:
        """Find existing member by phone or create ghost member.

        Args:
            tenant_id: Tenant ID
            phone: Phone number to search

        Returns:
            Existing or newly created TenantMember
        """
        if not phone:
            raise ValueError("Phone number required to identify member")

        # Try to find existing member
        stmt = select(TenantMember).where(
            TenantMember.tenant_id == tenant_id,
            TenantMember.phone == phone,
        )
        result = await self.db.execute(stmt)
        member = result.scalar_one_or_none()

        if member:
            return member

        # Create ghost member (role=guest)
        return await self.member_repo.create(
            tenant_id=tenant_id,
            name=f"Guest ({phone})",
            phone=phone,
            balance=0,
            role="guest",
        )
