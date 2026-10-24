"""add paid_amount column to transfers

Revision ID: 027_add_transfer_paid_amount
Revises: 015_add_cash_out_discounts
Create Date: 2026-06-15

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "027_add_transfer_paid_amount"  # pragma: allowlist secret
down_revision: Union[str, None] = "015_add_cash_out_discounts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "transfers",
        sa.Column(
            "paid_amount",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("transfers", "paid_amount")
