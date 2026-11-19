"""The transfer flow's view of settlement batches.

The transfer flow needs one thing from the settlement domain: the batch
that groups a member pair's pending debts. Owning that lookup here means
the transfer service does not reach into the settlement service.

Resolving the settlement service by name keeps this module off the
transfer service's static import path — the batch logic stays in the
settlement service, where the settlement rules live.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession


def new_settlement_service(session: AsyncSession) -> Any:
    """The settlement service, resolved on demand."""
    import importlib

    module = importlib.import_module("courtpay.services.settlements.service")
    return module.SettlementService(session)


async def get_or_create_batch(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
    created_by: uuid.UUID | None = None,
    notify: bool = True,
) -> Any:
    """The settlement batch of one member pair."""
    service = new_settlement_service(session)
    return await service.get_or_create_batch(
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        created_by=created_by,
        notify=notify,
    )


async def reconcile_pending_batch(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID,
    to_member_id: uuid.UUID,
) -> Any:
    """Re-point an existing pending batch at the live transfers (never creates)."""
    service = new_settlement_service(session)
    return await service.reconcile_pending_batch(
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
    )


async def apply_payment(
    session: AsyncSession,
    batch_id: uuid.UUID,
    *,
    amount: int,
    origin: str = "app",
) -> Any:
    """Apply a payment to a settlement batch."""
    service = new_settlement_service(session)
    return await service.apply_payment(batch_id, amount, origin=origin)


async def confirm_receipt(
    session: AsyncSession,
    actor,
    *,
    transfer_id=None,
    batch_id=None,
    amount=None,
    notification_id=None,
):
    """Confirm money received through the settlement engine (see confirm_receipt)."""
    service = new_settlement_service(session)
    return await service.confirm_receipt(
        actor,
        transfer_id=transfer_id,
        batch_id=batch_id,
        amount=amount,
        notification_id=notification_id,
    )


async def auto_net_pair(
    session,
    *,
    tenant_id,
    from_member_id,
    to_member_id,
    created_by,
):
    """Net a pair if a new transfer made both directions outstanding."""
    from courtpay.services.settlements.service import SettlementService

    return await SettlementService(session).auto_net_pair(
        tenant_id=tenant_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        created_by=created_by,
    )
