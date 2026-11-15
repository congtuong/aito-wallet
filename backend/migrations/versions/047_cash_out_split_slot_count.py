"""cash out split slot count

Revision ID: 047_cash_out_split_slot_count
Revises: 046_cash_out_quantity_decimal

A member may occupy more than one equal share of a line item: a player who
brings a friend counts as two slots.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "047_cash_out_split_slot_count"
down_revision: str | Sequence[str] | None = "046_cash_out_quantity_decimal"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "cash_out_line_splits",
        sa.Column("slot_count", sa.Integer(), server_default="1", nullable=False),
    )
    op.create_check_constraint(
        "ck_cash_out_line_splits_slot_count",
        "cash_out_line_splits",
        "slot_count >= 1 AND slot_count <= 1000",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_cash_out_line_splits_slot_count",
        "cash_out_line_splits",
        type_="check",
    )
    op.drop_column("cash_out_line_splits", "slot_count")
