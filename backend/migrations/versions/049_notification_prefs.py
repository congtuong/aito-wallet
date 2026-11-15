"""per-user notification channel preferences

Revision ID: 049_notification_prefs
Revises: 048_aggregate_pending_transfers

In-app is the primary surface and is always on. Telegram and email are
optional channels: a user may disable either without losing the notification
itself. Defaults stay ON so existing members keep the behaviour they had
before this column existed.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "049_notification_prefs"
down_revision: str | Sequence[str] | None = "048_aggregate_pending_transfers"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "notify_telegram",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "notify_email",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "notify_email")
    op.drop_column("users", "notify_telegram")
