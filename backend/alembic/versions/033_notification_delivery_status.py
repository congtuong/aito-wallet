"""add notification delivery_status jsonb outbox column

Revision ID: 033_notification_delivery_status
Revises: 032_fix_vote_user_fk
Create Date: 2026-10-01

Phase 01 of the notification outbox rewrite. Adds a JSONB column to track
per-channel delivery state on every notification row, plus a partial index
that lets the worker poll for rows with at least one pending channel due
for processing without scanning the whole table.
"""

from typing import Sequence, Union

from alembic import op


revision: str = "033_notification_delivery_status"
down_revision: Union[str, Sequence[str], None] = "032_fix_vote_user_fk"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE notifications "
        "ADD COLUMN delivery_status JSONB NOT NULL DEFAULT '{}'::jsonb"
    )
    op.execute(
        "CREATE INDEX ix_notifications_pending_any "
        "ON notifications (created_at) "
        "WHERE EXISTS ("
        "  SELECT 1 FROM jsonb_each(delivery_status) v "
        "  WHERE v.value->>'status' = 'pending'"
        ")"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_notifications_pending_any")
    op.execute("ALTER TABLE notifications DROP COLUMN IF EXISTS delivery_status")
