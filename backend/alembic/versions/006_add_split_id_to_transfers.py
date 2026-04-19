"""Add split_id foreign key to transfers table for 1:1 split-transfer relationship.

Revision ID: 006_add_split_id_to_transfers
Revises: 005_merge_payments_into_transfers
Create Date: 2026-04-18
"""

from alembic import op
import sqlalchemy as sa


revision = "006_add_split_id_to_transfers"
down_revision = "005_merge_payments_into_transfers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add split_id column with foreign key to cash_out_line_splits
    op.add_column(
        "transfers",
        sa.Column(
            "split_id",
            sa.UUID(),
            sa.ForeignKey(
                "cash_out_line_splits.id",
                ondelete="SET NULL",
            ),
            nullable=True,
        ),
    )

    # Create index on split_id for faster lookups
    op.create_index("ix_transfers_split_id", "transfers", ["split_id"])


def downgrade() -> None:
    # Drop the index and column
    op.drop_index("ix_transfers_split_id", "transfers")
    op.drop_column("transfers", "split_id")
