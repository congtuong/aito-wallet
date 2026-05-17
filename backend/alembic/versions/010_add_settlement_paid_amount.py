"""add paid_amount column to settlement_batches

Revision ID: 010_add_settlement_paid_amount
Revises: 009_settlement_batches
Create Date: 2026-05-16

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "010_add_settlement_paid_amount"
down_revision: Union[str, None] = "009_settlement_batches"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "settlement_batches",
        sa.Column(
            "paid_amount",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("settlement_batches", "paid_amount")
