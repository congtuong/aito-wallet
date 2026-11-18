"""per-user preferred banking app

Revision ID: 053_user_preferred_bank_app
Revises: 052_user_momo_link

Stores the VietQR app id (``mb``, ``vcb``, …) the payer uses, so the payment
dialog can preselect their app instead of asking on every debt. Optional;
unknown ids are ignored by the client.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "053_user_preferred_bank_app"
down_revision: str | Sequence[str] | None = "052_user_momo_link"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("preferred_bank_app", sa.String(length=20), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "preferred_bank_app")
