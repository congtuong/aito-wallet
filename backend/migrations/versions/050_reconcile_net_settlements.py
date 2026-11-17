"""reconcile legacy synthetic net settlements into FIFO offsets

Revision ID: 050_reconcile_net_settlements
Revises: 049_notification_prefs

The first net-settlement implementation completed both sides and created a
synthetic ``source='net_settlement'`` transfer for the net amount. The
current flow instead applies the smaller side FIFO against the larger side,
leaving the larger side's original rows open (one may be partially paid).

This data migration converts pending legacy groups to that representation:
cancel the synthetic row and its stale batch links, reopen the original rows,
consume the smaller direction, and link the remaining larger-direction rows
to the existing batch. Groups with cash already applied are left untouched.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "050_reconcile_net_settlements"
down_revision: str | Sequence[str] | None = "049_notification_prefs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_LEGACY_MARKER = "settled by net settlement"
_OFFSET_NOTE = " (offset by net settlement)"


def _legacy_groups(bind: sa.Connection):
    return bind.execute(
        sa.text(
            """
            SELECT t.id, t.tenant_id, t.from_member_id, t.to_member_id,
                   t.amount, sbt.settlement_batch_id
            FROM transfers t
            JOIN settlement_batch_transfers sbt ON sbt.transfer_id = t.id
            JOIN settlement_batches b ON b.id = sbt.settlement_batch_id
            WHERE t.source = 'net_settlement'
              AND t.status = 'pending'
              AND b.status = 'pending'
              AND b.paid_amount = 0
            ORDER BY t.created_at ASC, t.id ASC
            """
        )
    ).all()


def _originals(bind, tenant_id, synthetic_id, from_id, to_id):
    return bind.execute(
        sa.text(
            """
            SELECT id, from_member_id, to_member_id, amount, description,
                   created_at
            FROM transfers
            WHERE tenant_id = :tenant_id
              AND id <> :synthetic_id
              AND status = 'completed'
              AND (
                    (from_member_id = :from_id AND to_member_id = :to_id)
                 OR (from_member_id = :to_id AND to_member_id = :from_id)
              )
              AND LOWER(COALESCE(description, '')) LIKE '%' || :marker || '%'
            ORDER BY created_at ASC, id ASC
            """
        ),
        {
            "tenant_id": tenant_id,
            "synthetic_id": synthetic_id,
            "from_id": from_id,
            "to_id": to_id,
            "marker": _LEGACY_MARKER,
        },
    ).all()


def _has_real_payment_provenance(bind, originals, batch_id) -> bool:
    """Whether any original row has evidence of real payment history.

    The synthetic batch being unpaid says nothing about the originals: the
    old code overwrote their paid_amount with their full amount. Leave the
    group untouched unless every payment signal is absent.
    """
    ids = [row.id for row in originals]
    if not ids:
        return False
    tables = set(sa.inspect(bind).get_table_names())
    transfer_columns = {
        col["name"] for col in sa.inspect(bind).get_columns("transfers")
    }
    if "settled_by_webhook_id" in transfer_columns:
        marked = bind.execute(
            sa.text(
                "SELECT COUNT(*) FROM transfers "
                "WHERE id IN :ids AND settled_by_webhook_id IS NOT NULL"
            ).bindparams(sa.bindparam("ids", expanding=True)),
            {"ids": ids},
        ).scalar_one()
        if marked:
            return True
    if "verified_by" in transfer_columns:
        marked = bind.execute(
            sa.text(
                "SELECT COUNT(*) FROM transfers "
                "WHERE id IN :ids AND verified_by IS NOT NULL"
            ).bindparams(sa.bindparam("ids", expanding=True)),
            {"ids": ids},
        ).scalar_one()
        if marked:
            return True

    # A previous batch that actually received money is decisive.
    paid_batch = bind.execute(
        sa.text(
            """
            SELECT COUNT(*)
            FROM settlement_batch_transfers sbt
            JOIN settlement_batches b ON b.id = sbt.settlement_batch_id
            WHERE sbt.settlement_batch_id <> :batch_id
              AND sbt.transfer_id IN :ids
              AND (b.paid_amount > 0 OR b.status = 'paid')
            """
        ).bindparams(sa.bindparam("ids", expanding=True)),
        {"batch_id": batch_id, "ids": ids},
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


def _restore_original(bind, row):
    description = row.description or ""
    if description.strip().lower() == _LEGACY_MARKER:
        description = None
    else:
        description = (
            description.replace(f" ({_LEGACY_MARKER})", "")
            .replace(_LEGACY_MARKER, "")
            .strip()
            or None
        )
    bind.execute(
        sa.text(
            """
            UPDATE transfers
            SET status = 'pending',
                paid_amount = 0,
                completed_at = NULL,
                description = :description
            WHERE id = :id
            """
        ),
        {"id": row.id, "description": description},
    )


def _complete_offset(bind, transfer_id: str) -> None:
    bind.execute(
        sa.text(
            """
            UPDATE transfers
            SET status = 'completed',
                paid_amount = amount,
                completed_at = CURRENT_TIMESTAMP,
                description = CASE
                    WHEN description IS NULL OR description = ''
                    THEN 'Offset by net settlement'
                    ELSE description || :note
                END
            WHERE id = :id
            """
        ),
        {"id": transfer_id, "note": _OFFSET_NOTE},
    )


def _apply_target_offset(bind, rows, offset: int) -> None:
    remaining = offset
    for row in rows:
        if remaining <= 0:
            break
        take = min(row.amount, remaining)
        paid = take
        remaining -= take
        status = "completed" if paid >= row.amount else "partially_paid"
        bind.execute(
            sa.text(
                "UPDATE transfers SET paid_amount = :paid, status = :status, "
                "completed_at = CASE WHEN :paid >= amount "
                "THEN CURRENT_TIMESTAMP ELSE NULL END WHERE id = :id"
            ),
            {"id": row.id, "paid": paid, "status": status},
        )


def _reconcile_one(bind, synthetic, batch_id) -> bool:
    originals = _originals(
        bind,
        synthetic.tenant_id,
        synthetic.id,
        synthetic.from_member_id,
        synthetic.to_member_id,
    )
    if not originals:
        return False

    target = [
        row
        for row in originals
        if row.from_member_id == synthetic.from_member_id
        and row.to_member_id == synthetic.to_member_id
    ]
    opposite = [
        row
        for row in originals
        if row.from_member_id == synthetic.to_member_id
        and row.to_member_id == synthetic.from_member_id
    ]
    if not target or not opposite:
        return False

    # Never rewrite a group that still has an unrelated open row.
    open_other = bind.execute(
        sa.text(
            """
            SELECT COUNT(*) FROM transfers
            WHERE tenant_id = :tenant_id
              AND id <> :synthetic_id
              AND status IN ('pending', 'progressing', 'partially_paid')
              AND (
                    (from_member_id = :from_id AND to_member_id = :to_id)
                 OR (from_member_id = :to_id AND to_member_id = :from_id)
              )
            """
        ),
        {
            "tenant_id": synthetic.tenant_id,
            "synthetic_id": synthetic.id,
            "from_id": synthetic.from_member_id,
            "to_id": synthetic.to_member_id,
        },
    ).scalar_one()
    if open_other:
        return False

    target_gross = sum(row.amount for row in target)
    opposite_gross = sum(row.amount for row in opposite)
    if opposite_gross <= 0 or target_gross <= opposite_gross:
        return False
    if target_gross - opposite_gross != synthetic.amount:
        return False
    if _has_real_payment_provenance(bind, originals, batch_id):
        return False

    # Reopen originals before applying the offset.
    for row in originals:
        _restore_original(bind, row)

    # Any other pending batch for the pair is stale after the rewrite.
    batches = (
        bind.execute(
            sa.text(
                """
            SELECT id FROM settlement_batches
            WHERE tenant_id = :tenant_id
              AND status = 'pending'
              AND paid_amount = 0
              AND (
                    (from_member_id = :from_id AND to_member_id = :to_id)
                 OR (from_member_id = :to_id AND to_member_id = :from_id)
              )
            """
            ),
            {
                "tenant_id": synthetic.tenant_id,
                "from_id": synthetic.from_member_id,
                "to_id": synthetic.to_member_id,
            },
        )
        .scalars()
        .all()
    )
    for stale_id in batches:
        if stale_id != batch_id:
            bind.execute(
                sa.text(
                    "UPDATE settlement_batches SET status = 'cancelled' WHERE id = :id"
                ),
                {"id": stale_id},
            )

    bind.execute(
        sa.text("DELETE FROM settlement_batch_transfers WHERE transfer_id = :id"),
        {"id": synthetic.id},
    )
    bind.execute(
        sa.text(
            "UPDATE transfers SET status = 'cancelled', paid_amount = 0, "
            "completed_at = NULL, description = 'Superseded by FIFO net migration' "
            "WHERE id = :id"
        ),
        {"id": synthetic.id},
    )

    for row in opposite:
        _complete_offset(bind, row.id)

    _apply_target_offset(bind, target, opposite_gross)

    remaining = bind.execute(
        sa.text(
            """
            SELECT id, amount, paid_amount FROM transfers
            WHERE tenant_id = :tenant_id
              AND status IN ('pending', 'progressing', 'partially_paid')
              AND (
                    (from_member_id = :from_id AND to_member_id = :to_id)
                 OR (from_member_id = :to_id AND to_member_id = :from_id)
              )
            ORDER BY created_at ASC, id ASC
            """
        ),
        {
            "tenant_id": synthetic.tenant_id,
            "from_id": synthetic.from_member_id,
            "to_id": synthetic.to_member_id,
        },
    ).all()
    total = sum(row.amount - row.paid_amount for row in remaining)
    if total <= 0:
        bind.execute(
            sa.text(
                "UPDATE settlement_batches SET status = 'cancelled', "
                "total_amount = 0, transfer_count = 0 WHERE id = :id"
            ),
            {"id": batch_id},
        )
        return True

    bind.execute(
        sa.text(
            "DELETE FROM settlement_batch_transfers WHERE settlement_batch_id = :id"
        ),
        {"id": batch_id},
    )
    for row in remaining:
        bind.execute(
            sa.text(
                "INSERT INTO settlement_batch_transfers "
                "(settlement_batch_id, transfer_id) VALUES (:batch_id, :transfer_id)"
            ),
            {"batch_id": batch_id, "transfer_id": row.id},
        )
    bind.execute(
        sa.text(
            "UPDATE settlement_batches SET total_amount = :total, "
            "transfer_count = :count WHERE id = :id"
        ),
        {"id": batch_id, "total": total, "count": len(remaining)},
    )
    return True


def upgrade() -> None:
    bind = op.get_bind()
    migrated = 0
    skipped = 0
    for synthetic in _legacy_groups(bind):
        if _reconcile_one(bind, synthetic, synthetic.settlement_batch_id):
            migrated += 1
        else:
            skipped += 1
    print(
        f"Reconciled {migrated} legacy synthetic net settlements; "
        f"left {skipped} ambiguous groups unchanged."
    )


def downgrade() -> None:
    # The synthetic rows were superseded, not reconstructed; the old
    # representation cannot be derived safely from the FIFO rows.
    pass
