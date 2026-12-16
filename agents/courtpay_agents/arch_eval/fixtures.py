# ruff: noqa: EXE002  (the NTFS mount reports every file as executable)
"""Tenant data the eval prompts are built from.

The eval must ask about rows that exist: a prompt about a member the tenant
does not have grades nothing but "the model guessed". Every fixture here is
read with raw SQL against the agents' own database connection, so the eval
needs no MCP round trip before the first turn.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from sqlalchemy import text

from courtpay_agents.database import async_session_maker


@dataclass(frozen=True)
class Fixtures:
    tenant_id: str
    members: tuple[str, ...]
    categories: tuple[str, ...]
    expense_titles: tuple[str, ...]
    latest_expense_title: str | None
    event_titles: tuple[str, ...]
    recurring_titles: tuple[str, ...]
    active_recurring: tuple[str, ...]
    member_count: int
    monthly_total: int
    expense_status_counts: dict[str, int]
    transfer_status_counts: dict[str, int]

    def fingerprint(self) -> str:
        """Short digest of the data the prompts were built from.

        Two runs that produced different prompts cannot be compared, so the
        checkpoint records this and a resume warns instead of pretending.
        """
        payload = json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode()).hexdigest()[:16]


def latest_visible_expense(rows) -> str | None:
    """Title of the newest expense the default list can return.

    ``list_expenses`` drops cancelled cash-outs unless the caller asks for
    that status, so the oracle must skip them too: pointing at a cancelled
    row makes "the latest expense" unwinnable. ``rows`` arrive ordered
    ``created_at desc, id desc``.
    """
    for row in rows:
        if row.status != "cancelled":
            return row.title
    return None


async def load_fixtures(tenant_id: str) -> Fixtures:
    async with async_session_maker() as session:
        members = (
            await session.execute(
                text(
                    "select name from public.tenant_members "
                    "where tenant_id = :t and archived_at is null "
                    "order by name"
                ),
                {"t": tenant_id},
            )
        ).scalars().all()

        expenses = (
            await session.execute(
                text(
                    "select title, category, status, total_amount, created_at "
                    "from public.cash_outs where tenant_id = :t "
                    "order by created_at desc, id desc limit 50"
                ),
                {"t": tenant_id},
            )
        ).all()

        events = (
            await session.execute(
                text(
                    "select title from public.events where tenant_id = :t "
                    "order by start_time desc nulls last limit 20"
                ),
                {"t": tenant_id},
            )
        ).scalars().all()

        recurring = (
            await session.execute(
                text(
                    "select title, is_active from public.recurring_cash_outs "
                    "where tenant_id = :t order by created_at desc"
                ),
                {"t": tenant_id},
            )
        ).all()

        monthly_total = (
            await session.execute(
                text(
                    "select coalesce(sum(total_amount), 0) from public.cash_outs "
                    "where tenant_id = :t "
                    "and date_trunc('month', created_at) = date_trunc('month', now())"
                ),
                {"t": tenant_id},
            )
        ).scalar_one()

        statuses = (
            await session.execute(
                text(
                    "select status, count(*) from public.cash_outs "
                    "where tenant_id = :t group by status"
                ),
                {"t": tenant_id},
            )
        ).all()

        transfer_statuses = (
            await session.execute(
                text(
                    "select status, count(*) from public.transfers "
                    "where tenant_id = :t group by status"
                ),
                {"t": tenant_id},
            )
        ).all()

    # The same visibility rule as the tool: cancelled expenses are records,
    # not spending, and are only listed when asked for by status.
    visible_expenses = [row for row in expenses if row.status != "cancelled"]
    categories = tuple(
        sorted({row.category for row in visible_expenses if row.category})
    )
    return Fixtures(
        tenant_id=tenant_id,
        members=tuple(members),
        categories=categories,
        # Sorted, not a set's iteration order: Python randomises string hashes
        # per process, so an unsorted tuple would change the prompts between
        # two runs that read identical rows.
        expense_titles=tuple(sorted({row.title for row in visible_expenses})),
        latest_expense_title=latest_visible_expense(expenses),
        event_titles=tuple(events),
        recurring_titles=tuple(row.title for row in recurring),
        active_recurring=tuple(row.title for row in recurring if row.is_active),
        member_count=len(members),
        monthly_total=int(monthly_total or 0),
        expense_status_counts={row[0]: int(row[1]) for row in statuses},
        transfer_status_counts={row[0]: int(row[1]) for row in transfer_statuses},
    )
