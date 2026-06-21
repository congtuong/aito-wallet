"""settlement unique pending pair

Revision ID: d9e3f1c8a402
Revises: c4f1d8e9a2b3
Create Date: 2026-06-21

Re-asserts the partial unique index that prevents more than one pending
settlement batch per (tenant, from_member, to_member) pair, and cancels
duplicate pending batches that may have been created before the index
was in place.
"""

from typing import Sequence, Union

from alembic import op


revision: str = "d9e3f1c8a402"  # pragma: allowlist secret
down_revision: Union[str, None] = "c4f1d8e9a2b3"  # pragma: allowlist secret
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
