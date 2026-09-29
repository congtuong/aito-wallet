"""settlement unique pending pair

Revision ID: 029_settlement_unique_pending_pair
Revises: 028_set_null_on_cashout_delete
Create Date: 2026-06-21

Re-asserts the partial unique index that prevents more than one pending
settlement batch per (tenant, from_member, to_member) pair, and cancels
duplicate pending batches that may have been created before the index
was in place.
"""

from typing import Sequence, Union

from alembic import op


revision: str = "029_settlement_unique_pending_pair"  # pragma: allowlist secret
down_revision: Union[str, None] = (
    "028_set_null_on_cashout_delete"  # pragma: allowlist secret
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Cancel all but the oldest pending batch for any (tenant, from, to) pair.
    op.execute(
        """
        UPDATE settlement_batches
        SET status = 'cancelled'
        WHERE id IN (
            SELECT id FROM (
                SELECT id,
                       ROW_NUMBER() OVER (
                           PARTITION BY tenant_id, from_member_id, to_member_id
                           ORDER BY created_at ASC
                       ) AS rn
                FROM settlement_batches
                WHERE status = 'pending'
            ) ranked
            WHERE rn > 1
        )
        """
    )

    # Re-create the partial unique index (idempotent).
    op.execute("DROP INDEX IF EXISTS uq_settlement_batches_pending_pair")
    op.execute(
        "CREATE UNIQUE INDEX uq_settlement_batches_pending_pair "
        "ON settlement_batches (tenant_id, from_member_id, to_member_id) "
        "WHERE status = 'pending'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_settlement_batches_pending_pair")
