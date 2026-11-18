"""per-user MoMo receive link

Revision ID: 052_user_momo_link
Revises: 051_backfill_opposite_netting

A MoMo receive link is the creditor's personal payout address for the
member-to-member QR surface. It is optional and independent from the bank
trio: a member may set one, both, or neither. Only https links on the MoMo
hosts are stored (validated in the API and service layer).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "052_user_momo_link"
down_revision: str | Sequence[str] | None = "051_backfill_opposite_netting"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("momo_link", sa.String(length=200), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "momo_link")
