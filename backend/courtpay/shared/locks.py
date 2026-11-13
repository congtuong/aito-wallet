"""Cross-table lock ordering for the money flows.

Every writer that changes a transfer's status/amount or a batch's totals takes
one lock order, so two flows can never grab the same rows in opposite orders:

    pair advisory lock -> settlement batch row -> transfer rows (id order)
        -> action token row

The pair lock is a PostgreSQL transaction-scoped advisory lock keyed by the
tenant and the two members of the debt pair (sorted, so A→B and B→A share it).
SQLite — the offline test suite — has no advisory locks; its tests are serial,
and the ordering itself is covered by the PostgreSQL concurrency tests.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


def _pair_key(
    tenant_id: uuid.UUID,
    first: uuid.UUID | None,
    second: uuid.UUID | None,
) -> str:
    """A stable key for the unordered pair (topups use ``-`` for the missing side)."""
    # Keep both positions: a pair may name the same member twice (a cash-out
    # whose creator is also its payer), and the key must stay symmetric.
    sides = sorted([str(first) if first else "-", str(second) if second else "-"])
    return f"{tenant_id}:{sides[0]}:{sides[1]}"


async def lock_pair(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    first: uuid.UUID | None,
    second: uuid.UUID | None,
) -> None:
    """Serialise every writer of this member pair for the rest of the transaction."""
    bind = session.get_bind()
    if bind is None or bind.dialect.name != "postgresql":
        return
    await session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": _pair_key(tenant_id, first, second)},
    )
