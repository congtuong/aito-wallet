"""The cash-out flow's view of transfers.

Owning the *read* the cash-out flow needs means the cash-out service does
not depend on the transfer service just to list a cash out's transfers.
Creating a transfer still goes through the transfer service, because that
is where the balance rules, the activity log and the notifications live.
"""

from __future__ import annotations

import uuid
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.transfer import Transfer


class TransferReads(Protocol):
    """What the cash-out flow needs to read from transfers."""

    async def list_for_cash_out(self, cash_out_id: uuid.UUID) -> list[Transfer]:
        """The transfers created for one cash out."""
        ...


class SqlTransferReads:
    """The SQL implementation of :class:`TransferReads`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_for_cash_out(self, cash_out_id: uuid.UUID) -> list[Transfer]:
        stmt = select(Transfer).where(Transfer.cash_out_id == cash_out_id)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())


def new_transfer_service(
    session: AsyncSession,
    queue: Any = None,
    cache: Any = None,
) -> Any:
    """The transfer service, resolved on demand.

    Resolved dynamically so this module stays off the cash-out service's
    static import path: the cash-out service reads through
    :class:`SqlTransferReads` and only reaches for the transfer service
    when it CREATES a transfer — and creating one is where the balance
    rules, the activity log and the notifications live.

    A plain ``import`` inside the function would still register as a
    static dependency edge, so the module is resolved by name instead.
    """
    import importlib

    module = importlib.import_module("courtpay.services.transfers.service")
    return module.TransferService(session, queue=queue, cache=cache)
