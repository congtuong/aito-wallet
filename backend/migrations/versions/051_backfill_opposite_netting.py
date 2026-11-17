"""backfill FIFO netting for existing opposite outstanding transfers

Revision ID: 051_backfill_opposite_netting
Revises: 050_reconcile_net_settlements

The runtime now nets a pair when a new transfer creates both directions. Pairs
that already existed before that behavior keep two opposite obligations, so
the settlement page still shows gross rows. This migration applies the same
FIFO offset to those pairs: the smaller direction becomes completed, its
remaining amount is applied oldest-first to the larger direction, and the
larger direction's remaining rows become one pending batch.

Groups with cash-payment provenance, a paid pending batch, or a legacy
synthetic row are left unchanged and reported.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "051_backfill_opposite_netting"
down_revision: str | Sequence[str] | None = "050_reconcile_net_settlements"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OFFSET_NOTE = " (offset by net settlement)"


def _outstanding(bind: sa.Connection):
    return bind.execute(
        sa.text(
            """
            SELECT id, tenant_id, from_member_id, to_member_id, amount,
                   paid_amount, status, created_at, source
            FROM transfers
            WHERE from_member_id IS NOT NULL
              AND to_member_id IS NOT NULL
              AND status IN ('pending', 'progressing', 'partially_paid')
            ORDER BY created_at ASC, id ASC
            """
        )
    ).all()


def _provenance(bind, ids: list[str]) -> bool:
    if not ids:
        return False
    tables = set(sa.inspect(bind).get_table_names())
    columns = {c["name"] for c in sa.inspect(bind).get_columns("transfers")}
    if "settled_by_webhook_id" in columns:
        marked = bind.execute(
            sa.text(
                "SELECT COUNT(*) FROM transfers "
                "WHERE id IN :ids AND settled_by_webhook_id IS NOT NULL"
            ).bindparams(sa.bindparam("ids", expanding=True)),
            {"ids": ids},
        ).scalar_one()
        if marked:
            return True
    if "verified_by" in columns:
        marked = bind.execute(
            sa.text(
                "SELECT COUNT(*) FROM transfers "
                "WHERE id IN :ids AND verified_by IS NOT NULL"
            ).bindparams(sa.bindparam("ids", expanding=True)),
            {"ids": ids},
        ).scalar_one()
        if marked:
            return True

    paid_batch = bind.execute(
        sa.text(
            """
            SELECT COUNT(*)
            FROM settlement_batch_transfers sbt
            JOIN settlement_batches b ON b.id = sbt.settlement_batch_id
            WHERE sbt.transfer_id IN :ids
              AND (b.paid_amount > 0 OR b.status = 'paid')
            """
        ).bindparams(sa.bindparam("ids", expanding=True)),
        {"ids": ids},
    ).scalar_one()
    if paid_batch:
        return True

    if "payment_webhooks" in tables:
        webhook = bind.execute(
            sa.text(
                "SELECT COUNT(*) FROM payment_webhooks "
                "WHERE matched_transfer_id IN :ids"
            ).bindparams(sa.bindparam("ids", expanding=True)),
            {"ids": ids},
        ).scalar_one()
        if webhook:
            return True

    if "activity_logs" in tables:
        activity = bind.execute(
            sa.text(
                """
                SELECT COUNT(*)
                FROM activity_logs
                WHERE entity_id IN :ids
                  AND entity_type IN ('transfer', 'payment')
                  AND action IN ('completed', 'payment_applied', 'approved', 'verified')
                """
            ).bindparams(sa.bindparam("ids", expanding=True)),
            {"ids": ids},
        ).scalar_one()
        if activity:
            return True

    return False


def _pending_batches(bind, tenant_id, member_ids: set[str]):
    if len(member_ids) != 2:
        return []
    first, second = sorted(member_ids)
    return bind.execute(
        sa.text(
            """
            SELECT id, from_member_id, to_member_id, paid_amount, bank_config_id
            FROM settlement_batches
            WHERE tenant_id = :tenant_id
              AND status = 'pending'
              AND from_member_id IN (:first, :second)
              AND to_member_id IN (:first, :second)
            """
        ),
        {"tenant_id": tenant_id, "first": first, "second": second},
    ).all()


def _apply_target_offset(bind, rows, offset: int) -> None:
    remaining = offset
    for row in rows:
        if remaining <= 0:
            break
        due = row.amount - (row.paid_amount or 0)
        if due <= 0:
            continue
        take = min(due, remaining)
        paid = (row.paid_amount or 0) + take
        status = "completed" if paid >= row.amount else "partially_paid"
        bind.execute(
            sa.text(
                """
                UPDATE transfers
                SET paid_amount = :paid, status = :status,
                    completed_at = CASE WHEN :paid >= amount
                        THEN CURRENT_TIMESTAMP ELSE NULL END
                WHERE id = :id
                """
            ),
            {"id": row.id, "paid": paid, "status": status},
        )
        remaining -= take


def _complete_offset(bind, row) -> None:
    bind.execute(
        sa.text(
            """
            UPDATE transfers
            SET status = 'completed', paid_amount = amount,
                completed_at = CURRENT_TIMESTAMP,
                description = CASE
                    WHEN description IS NULL OR description = ''
                    THEN 'Offset by net settlement'
                    ELSE description || :note
                END
            WHERE id = :id
            """
        ),
        {"id": row.id, "note": _OFFSET_NOTE},
    )


def _recalculate_balances(bind, member_ids: set[str]) -> None:
    for member_id in member_ids:
        topup = bind.execute(
            sa.text(
                "SELECT COALESCE(SUM(amount), 0) FROM transfers "
                "WHERE to_member_id = :id AND from_member_id IS NULL "
                "AND status = 'completed'"
            ),
            {"id": member_id},
        ).scalar_one()
        received = bind.execute(
            sa.text(
                "SELECT COALESCE(SUM(amount - paid_amount), 0) FROM transfers "
                "WHERE to_member_id = :id AND from_member_id IS NOT NULL "
                "AND status IN ('pending', 'progressing', 'partially_paid')"
            ),
            {"id": member_id},
        ).scalar_one()
        sent = bind.execute(
            sa.text(
                "SELECT COALESCE(SUM(amount - paid_amount), 0) FROM transfers "
                "WHERE from_member_id = :id "
                "AND status IN ('pending', 'progressing', 'partially_paid')"
            ),
            {"id": member_id},
        ).scalar_one()
        bind.execute(
            sa.text("UPDATE tenant_members SET balance = :balance WHERE id = :id"),
            {"id": member_id, "balance": topup + received - sent},
        )


def _net_pairs(bind) -> tuple[int, int]:
    grouped: dict[tuple, list] = defaultdict(list)
    for row in _outstanding(bind):
        pair_key = (row.tenant_id, frozenset((row.from_member_id, row.to_member_id)))
        grouped[pair_key].append(row)

    netted = 0
    skipped = 0
    affected: set[str] = set()
    for (tenant_id, members), rows in grouped.items():
        if len(members) != 2:
            continue
        first, second = sorted(members)

        def total(src, dst):
            return sum(
                (r.amount - (r.paid_amount or 0))
                for r in rows
                if r.from_member_id == src and r.to_member_id == dst
            )

        ab = total(first, second)
        ba = total(second, first)
        if ab <= 0 or ba <= 0:
            continue

        ids = [r.id for r in rows]
        if any(r.source == "net_settlement" for r in rows) or _provenance(bind, ids):
            skipped += 1
            continue

        batches = _pending_batches(bind, tenant_id, members)
        if any(batch.paid_amount for batch in batches):
            skipped += 1
            continue

        target_from, target_to = (first, second) if ab > ba else (second, first)
        target = [
            r
            for r in rows
            if r.from_member_id == target_from and r.to_member_id == target_to
        ]
        opposite = [
            r
            for r in rows
            if r.from_member_id == target_to and r.to_member_id == target_from
        ]
        opposite_gross = sum(r.amount - (r.paid_amount or 0) for r in opposite)
        if opposite_gross <= 0:
            continue

        for batch in batches:
            bind.execute(
                sa.text(
                    "UPDATE settlement_batches SET status = 'cancelled' WHERE id = :id"
                ),
                {"id": batch.id},
            )

        for row in opposite:
            _complete_offset(bind, row)
        _apply_target_offset(bind, target, opposite_gross)

        # Re-read updated paid amounts before creating the batch.
        refreshed = []
        for r in target:
            updated = bind.execute(
                sa.text(
                    "SELECT id, amount, paid_amount, status FROM transfers WHERE id = :id"
                ),
                {"id": r.id},
            ).one()
            if updated.status in ("pending", "progressing", "partially_paid"):
                refreshed.append(updated)
        if not refreshed:  # pragma: no cover - net was positive
            skipped += 1
            continue

        batch_id = str(uuid.uuid4())
        total_remaining = sum(r.amount - (r.paid_amount or 0) for r in refreshed)
        bank_config_id = None
        target_batches = [b for b in batches if b.from_member_id == target_from]
        if target_batches and target_batches[0].bank_config_id:
            bank_config_id = target_batches[0].bank_config_id
        bind.execute(
            sa.text(
                """
                INSERT INTO settlement_batches
                (id, tenant_id, from_member_id, to_member_id, total_amount,
                 transfer_count, paid_amount, status, bank_config_id, created_by,
                 created_at)
                VALUES
                (:id, :tenant_id, :from_id, :to_id, :total, :count, 0,
                 'pending', :bank_config_id, :created_by, CURRENT_TIMESTAMP)
                """
            ),
            {
                "id": batch_id,
                "tenant_id": tenant_id,
                "from_id": target_from,
                "to_id": target_to,
                "total": total_remaining,
                "count": len(refreshed),
                "bank_config_id": bank_config_id,
                "created_by": target_from,
            },
        )
        for r in refreshed:
            bind.execute(
                sa.text(
                    "INSERT INTO settlement_batch_transfers "
                    "(settlement_batch_id, transfer_id) VALUES (:batch, :transfer)"
                ),
                {"batch": batch_id, "transfer": r.id},
            )

        affected |= members
        netted += 1

    _recalculate_balances(bind, affected)
    return netted, skipped


def upgrade() -> None:
    netted, skipped = _net_pairs(op.get_bind())
    print(
        f"Backfilled {netted} opposite transfer pairs; "
        f"left {skipped} ambiguous pairs unchanged."
    )


def downgrade() -> None:
    # FIFO netting is a one-way data normalization; the original gross rows
    # cannot be reconstructed without payment history.
    pass
