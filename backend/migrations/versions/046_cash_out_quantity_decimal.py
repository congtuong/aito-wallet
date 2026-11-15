"""cash out line quantity as decimal

Revision ID: 046_cash_out_quantity_decimal
Revises: 045_notification_action_tokens

Line items may be measured in fractional units (0.5 kg, 1.5 hours). The
column keeps three decimals; money columns remain integers.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "046_cash_out_quantity_decimal"
down_revision: str | Sequence[str] | None = "045_notification_action_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "cash_out_line_items",
        "quantity",
        existing_type=sa.Integer(),
        type_=sa.Numeric(12, 3),
        existing_server_default="1",
        server_default="1",
        nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "cash_out_line_items",
        "quantity",
        existing_type=sa.Numeric(12, 3),
        type_=sa.Integer(),
        existing_server_default="1",
        server_default="1",
        nullable=False,
        postgresql_using="round(quantity)::integer",
    )
