"""A fingerprint of the terms a decision link was minted against.

The link always resolves the *current* row; if the amount or the split changed
since the message was sent, the digests differ and the action is refused as
superseded instead of approving terms nobody saw.
"""

from __future__ import annotations

import hashlib
import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.cash_out import CashOut, CashOutLineItem, CashOutLineSplit
from courtpay.models.event import Event
from courtpay.models.settlement import SettlementBatch
from courtpay.models.transfer import Transfer


def _sha(payload: object) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


async def _cash_out_digest(session: AsyncSession, target_id: uuid.UUID) -> str | None:
    cash_out = await session.get(CashOut, target_id)
    if cash_out is None:
        return None
    splits = (
        await session.execute(
            select(CashOutLineSplit.member_id, CashOutLineSplit.share_amount)
            .join(
                CashOutLineItem,
                CashOutLineItem.id == CashOutLineSplit.cash_out_line_item_id,
            )
            .where(CashOutLineItem.cash_out_id == target_id)
        )
    ).all()
    shares: dict[str, int] = {}
    for member_id, amount in splits:
        shares[str(member_id)] = shares.get(str(member_id), 0) + int(amount)
    return _sha(
        {
            "id": str(cash_out.id),
            "paid_by": str(cash_out.paid_by),
            "total": cash_out.total_amount,
            "discount": cash_out.discount_amount,
            "status": cash_out.status,
            "shares": shares,
        }
    )


async def _transfer_digest(session: AsyncSession, target_id: uuid.UUID) -> str | None:
    transfer = await session.get(Transfer, target_id)
    if transfer is None:
        return None
    return _sha(
        {
            "id": str(transfer.id),
            "from": str(transfer.from_member_id),
            "to": str(transfer.to_member_id),
            "amount": transfer.amount,
            "paid": transfer.paid_amount,
            "status": transfer.status,
        }
    )


async def _settlement_digest(session: AsyncSession, target_id: uuid.UUID) -> str | None:
    batch = await session.get(SettlementBatch, target_id)
    if batch is None:
        return None
    return _sha(
        {
            "id": str(batch.id),
            "from": str(batch.from_member_id),
            "to": str(batch.to_member_id),
            "total": batch.total_amount,
            "count": batch.transfer_count,
            "paid": batch.paid_amount,
            "status": batch.status,
        }
    )


async def _event_digest(session: AsyncSession, target_id: uuid.UUID) -> str | None:
    event = await session.get(Event, target_id)
    if event is None:
        return None
    return _sha(
        {
            "id": str(event.id),
            "title": event.title,
            "status": event.status,
            "start": event.start_time,
            "end": event.end_time,
            "location": event.location,
        }
    )


_DIGESTS = {
    "cash_out": _cash_out_digest,
    "transfer": _transfer_digest,
    "settlement": _settlement_digest,
    "event": _event_digest,
}


async def digest_for(
    session: AsyncSession, target_type: str, target_id: uuid.UUID
) -> str | None:
    """The digest of the target's current terms, or None when it is gone."""
    fn = _DIGESTS.get(target_type)
    if fn is None:
        return None
    return await fn(session, target_id)
