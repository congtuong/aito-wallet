"""Payment service for manual payments and webhook ingestion."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.payment import PaymentWebhook
from courtpay.models.tenant_member import TenantMember
from courtpay.models.transfer import Transfer
from courtpay.models.user import User
from courtpay.services.payments.protocols import PaymentParser
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.services.cache.service import CacheService
from courtpay.tasks.queue import TaskQueue
from courtpay.services.payments.manual import PaymentManualMixin
from courtpay.services.payments.qr import PaymentQrMixin
from courtpay.services.payments.reviews import PaymentReviewsMixin
from courtpay.services.payments.payment_webhooks import PaymentWebhooksMixin


class PaymentService(
    PaymentWebhooksMixin,
    PaymentManualMixin,
    PaymentReviewsMixin,
    PaymentQrMixin,
):
    """Service for manual payment workflows and payment webhooks."""

    def __init__(
        self,
        db: AsyncSession,
        parser: PaymentParser,
        cache: CacheService | None = None,
        queue: TaskQueue | None = None,
    ) -> None:
        self.db = db
        self.parser = parser
        self.webhook_repo = SQLAlchemyRepository(PaymentWebhook, db)
        self.member_repo = SQLAlchemyRepository(TenantMember, db)
        self.user_repo = SQLAlchemyRepository(User, db)
        self.transfer_repo = SQLAlchemyRepository(Transfer, db)
        self.cache = cache
        self.queue = queue

    async def list_payments(
        self,
        tenant_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        source: str | None = None,
        status: str | None = None,
        exclude_status: list[str] | None = None,
        member_id: uuid.UUID | None = None,
    ) -> tuple[list[Transfer], int]:
        stmt = select(Transfer).where(
            Transfer.tenant_id == tenant_id,
            Transfer.from_member_id.is_(None),
        )
        if source:
            stmt = stmt.where(Transfer.source == source)
        if status:
            stmt = stmt.where(Transfer.status == status)
        if exclude_status:
            stmt = stmt.where(Transfer.status.not_in(exclude_status))
        if member_id:
            stmt = stmt.where(Transfer.to_member_id == member_id)

        stmt = stmt.order_by(Transfer.created_at.desc(), Transfer.id.desc())

        return await self.transfer_repo.get_paginated(
            stmt=stmt, page=page, page_size=page_size
        )
