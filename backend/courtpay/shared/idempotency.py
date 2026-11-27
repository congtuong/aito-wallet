"""Claim a client request's idempotency key exactly once.

The clients that move money send ``Idempotency-Key`` with every write. The
claim is an insert on a unique triple, so a retried request either becomes
a new claim or is recognised as the same request — never a second payment.

Callers claim *before* mutating, then bind the result to the claim in the
same transaction. A replay reads the stored result instead of re-applying:

    claim = await IdempotencyService(session).claim(...)
    if claim.replayed:
        return await existing_result(claim.record)
    ...mutate...
    await service.bind_result(claim, result_transfer_id=transfer.id)
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.payment_application import PaymentApplication

#: Scopes keep one key from colliding across unrelated operations.
SETTLEMENT_CONFIRM = "settlement_confirm"
MANUAL_PAYMENT = "manual_payment"

MAX_KEY_LENGTH = 128


@dataclass(frozen=True)
class Claim:
    """The row this request owns, and whether an earlier request owned it."""

    record: PaymentApplication
    replayed: bool


class IdempotencyService:
    """The one place a client's idempotency key is claimed or replayed."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def claim(
        self,
        *,
        tenant_id: uuid.UUID,
        scope: str,
        key: str | None,
        actor_member_id: uuid.UUID | None = None,
        target_id: uuid.UUID | None = None,
        amount: int | None = None,
    ) -> Claim | None:
        """Claim *key*, or return the claim an earlier request made with it.

        ``None`` means the client sent no key (legacy callers keep their
        previous behaviour). An empty or too-long key is a caller error.
        """
        normalized = (key or "").strip()
        if not normalized:
            return None
        if len(normalized) > MAX_KEY_LENGTH:
            raise ValueError(
                f"Idempotency key must be at most {MAX_KEY_LENGTH} characters"
            )

        existing = await self._find(tenant_id, scope, normalized)
        if existing is not None:
            return Claim(existing, True)

        try:
            async with self.session.begin_nested():
                record = PaymentApplication(
                    tenant_id=tenant_id,
                    scope=scope,
                    idempotency_key=normalized,
                    actor_member_id=actor_member_id,
                    target_id=target_id,
                    amount=amount,
                )
                self.session.add(record)
                await self.session.flush()
        except IntegrityError:
            # A concurrent retry committed first; its row is the result.
            existing = await self._find(tenant_id, scope, normalized)
            if existing is None:
                raise
            return Claim(existing, True)
        return Claim(record, False)

    async def bind_result(
        self,
        claim: Claim | None,
        *,
        result_transfer_id: uuid.UUID | None = None,
    ) -> None:
        """Record what the first request produced, atomically with it."""
        if claim is None or claim.replayed:
            return
        claim.record.result_transfer_id = result_transfer_id
        await self.session.flush()

    async def _find(
        self,
        tenant_id: uuid.UUID,
        scope: str,
        key: str,
    ) -> PaymentApplication | None:
        stmt = select(PaymentApplication).where(
            PaymentApplication.tenant_id == tenant_id,
            PaymentApplication.scope == scope,
            PaymentApplication.idempotency_key == key,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()
