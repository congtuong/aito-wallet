"""notification action tokens

Revision ID: 045_notification_action_tokens
Revises: 044_recurring_next_run_tz

One row per decision button (approve / reject / confirm) attached to a
notification. The token string is an HMAC over the row and is never stored.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "045_notification_action_tokens"
down_revision: Union[str, Sequence[str], None] = "044_recurring_next_run_tz"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "notification_action_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "notification_id",
            sa.Uuid(),
            sa.ForeignKey("notifications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "member_id",
            sa.Uuid(),
            sa.ForeignKey("tenant_members.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("target_type", sa.String(), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("terms_digest", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("used_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_action_tokens_notification_id",
        "notification_action_tokens",
        ["notification_id"],
    )
    op.create_index(
        "ix_action_tokens_member_id", "notification_action_tokens", ["member_id"]
    )
    op.create_index(
        "ix_action_tokens_target",
        "notification_action_tokens",
        ["target_type", "target_id"],
    )
    op.create_index(
        "ix_action_tokens_expires_at", "notification_action_tokens", ["expires_at"]
    )


def downgrade() -> None:
    op.drop_table("notification_action_tokens")
