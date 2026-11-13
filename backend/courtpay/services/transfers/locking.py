"""The one way to read a transfer that is about to change.

The lock is taken before the status is read: otherwise an approve and a reject
arriving together both see ``progressing`` and the later commit silently
overwrites the first decision.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.transfer import Transfer


async def load_locked_transfer(
    session: AsyncSession,
    transfer_id: uuid.UUID,
) -> Transfer | None:
    """The transfer row, locked, with its stored values (not a cached copy)."""
    stmt = (
        select(Transfer)
        .where(Transfer.id == transfer_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return (await session.execute(stmt)).scalar_one_or_none()
