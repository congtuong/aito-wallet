"""add notification delivery_status jsonb outbox column

Revision ID: 033_notification_delivery_status
Revises: 032_fix_vote_user_fk
Create Date: 2026-10-01

Phase 01 of the notification outbox rewrite. Adds a JSONB column to track
per-channel delivery state on every notification row, plus a denormalized
``has_pending`` boolean (synced via trigger) so the worker can poll for
rows with at least one pending channel without scanning the whole table.

Postgres partial index predicates cannot contain subqueries, so the
"exists pending channel" check is materialised into a column the trigger
keeps in sync.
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
        "ALTER TABLE notifications "
        "ADD COLUMN has_pending BOOLEAN NOT NULL DEFAULT FALSE"
    )

    # Backfill has_pending for any existing rows.
    op.execute(
        "UPDATE notifications SET has_pending = EXISTS ("
        "  SELECT 1 FROM jsonb_each(delivery_status) v "
        "  WHERE v.value->>'status' = 'pending'"
        ")"
    )

    # Trigger keeps has_pending in sync on INSERT/UPDATE OF delivery_status.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION notifications_sync_has_pending()
        RETURNS TRIGGER AS $$
        BEGIN
          NEW.has_pending := EXISTS (
            SELECT 1 FROM jsonb_each(NEW.delivery_status) v
            WHERE v.value->>'status' = 'pending'
          );
          RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_notifications_has_pending
          BEFORE INSERT OR UPDATE OF delivery_status ON notifications
          FOR EACH ROW
          EXECUTE FUNCTION notifications_sync_has_pending();
        """
    )

    op.execute(
        "CREATE INDEX ix_notifications_pending_any "
        "ON notifications (created_at) "
        "WHERE has_pending"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_notifications_pending_any")
    op.execute("DROP TRIGGER IF EXISTS trg_notifications_has_pending ON notifications")
    op.execute("DROP FUNCTION IF EXISTS notifications_sync_has_pending()")
    op.execute("ALTER TABLE notifications DROP COLUMN IF EXISTS has_pending")
    op.execute("ALTER TABLE notifications DROP COLUMN IF EXISTS delivery_status")
