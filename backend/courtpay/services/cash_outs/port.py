"""The recurring flow's view of cash outs.

The recurring flow needs one thing from the cash-out domain: creating a
cash out. Owning that call here means the recurring service does not
reach into the cash-out service.

Resolving the cash-out service by name keeps this module off the
recurring service's static import path — the cash-out rules stay in the
cash-out service, where the balance logic lives.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession


def new_cash_out_service(session: AsyncSession) -> Any:
    """The cash-out service, resolved on demand."""
    import importlib

    module = importlib.import_module("courtpay.services.cash_outs.service")
    return module.CashOutService(session)
