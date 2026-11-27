"""One row per client request that moves money, keyed by the client's key.

A retry must not apply a payment twice. Providers give bank webhooks a
natural key (their transaction id); our own clients give theirs through the
``Idempotency-Key`` header. This table is the authority for the second
case: the unique triple makes the claim a single insert, and the row keeps
what the first request produced so a replay can answer with it.
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from courtpay.models.base import Base, BaseMixin


class PaymentApplication(Base, BaseMixin):
    __tablename__ = "payment_applications"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "scope",
            "idempotency_key",
            name="uq_payment_applications_tenant_scope_key",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    #: Which operation the key belongs to (``settlement_confirm``,
    #: ``manual_payment``). The same key may be reused in another scope.
    scope: Mapped[str] = mapped_column(String(32))
    idempotency_key: Mapped[str] = mapped_column(String(128))
    actor_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id", ondelete="SET NULL"), nullable=True
    )
    #: What the request acted on (a settlement batch, a member, …).
    target_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    amount: Mapped[int | None] = mapped_column(Integer, nullable=True)
    #: What the first request produced, for a replay to return as-is.
    result_transfer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("transfers.id", ondelete="SET NULL"), nullable=True
    )
