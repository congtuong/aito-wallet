"""aggregate pending settlement transfers per debtor

Revision ID: 048_aggregate_pending_transfers
Revises: 047_cash_out_split_slot_count

Before this revision a closed cash-out created one transfer per line-item
split. The same debtor could therefore have several pending transfers for a
single invoice. Collapse those pending rows into one transfer per
(cash-out, debtor, creditor), preserving the total outstanding amount.

Groups that already contain completed/partially-paid rows are intentionally
left untouched: merging settled history needs a payment audit decision, not a
mechanical data migration.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "048_aggregate_pending_transfers"
down_revision: str | Sequence[str] | None = "047_cash_out_split_slot_count"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _aggregate_pending_groups(bind: sa.Connection) -> int:
    groups = bind.execute(
        sa.text(
            """
            SELECT cash_out_id, from_member_id, to_member_id
            FROM transfers t
            WHERE cash_out_id IS NOT NULL
              AND from_member_id IS NOT NULL
              AND status = 'pending'
              AND NOT EXISTS (
                  SELECT 1
                  FROM transfers sibling
                  WHERE sibling.cash_out_id = t.cash_out_id
                    AND sibling.from_member_id = t.from_member_id
                    AND sibling.to_member_id = t.to_member_id
                    AND sibling.status <> 'pending'
              )
            GROUP BY cash_out_id, from_member_id, to_member_id
            HAVING COUNT(*) > 1
            """
        )
    ).all()

    for cash_out_id, from_member_id, to_member_id in groups:
        rows = bind.execute(
            sa.text(
                """
                SELECT id, amount
                FROM transfers
                WHERE cash_out_id = :cash_out_id
                  AND from_member_id = :from_member_id
                  AND to_member_id = :to_member_id
                  AND status = 'pending'
                ORDER BY (split_id IS NULL) DESC, created_at ASC, id ASC
                """
            ),
            {
                "cash_out_id": cash_out_id,
                "from_member_id": from_member_id,
                "to_member_id": to_member_id,
            },
        ).all()
        if len(rows) < 2:
            continue

        keeper_id = rows[0].id
        total = sum(row.amount for row in rows)
        duplicate_ids = [row.id for row in rows[1:]]

        bind.execute(
            sa.text(
                """
                UPDATE transfers
                SET amount = :amount,
                    split_id = NULL
                WHERE id = :id
                """
            ),
            {"amount": total, "id": keeper_id},
        )

        bind.execute(
            sa.text(
                "UPDATE payment_webhooks SET matched_transfer_id = :keeper_id "
                "WHERE matched_transfer_id IN :ids"
            ).bindparams(sa.bindparam("ids", expanding=True)),
            {"keeper_id": keeper_id, "ids": duplicate_ids},
        )

        bind.execute(
            sa.text("DELETE FROM transfers WHERE id IN :ids").bindparams(
                sa.bindparam("ids", expanding=True)
            ),
            {"ids": duplicate_ids},
        )

    return len(groups)


def _refresh_pending_batches(bind: sa.Connection) -> None:
    """Recompute batch totals after duplicate transfer rows are removed."""
    bind.execute(
        sa.text(
            """
            UPDATE settlement_batches
            SET total_amount = COALESCE((
                    SELECT SUM(t.amount - t.paid_amount)
                    FROM settlement_batch_transfers sbt
                    JOIN transfers t ON t.id = sbt.transfer_id
                    WHERE sbt.settlement_batch_id = settlement_batches.id
                      AND t.status IN ('pending', 'progressing', 'partially_paid')
                ), 0),
                transfer_count = (
                    SELECT COUNT(*)
                    FROM settlement_batch_transfers sbt
                    JOIN transfers t ON t.id = sbt.transfer_id
                    WHERE sbt.settlement_batch_id = settlement_batches.id
                      AND t.status IN ('pending', 'progressing', 'partially_paid')
                )
            WHERE status = 'pending'
            """
        )
    )


def upgrade() -> None:
    bind = op.get_bind()
    groups = _aggregate_pending_groups(bind)
    _refresh_pending_batches(bind)
    print(f"Aggregated {groups} pending settlement-transfer groups.")


def downgrade() -> None:
    # This is a destructive data normalization; the original per-split rows
    # cannot be reconstructed from the aggregate.
    pass
