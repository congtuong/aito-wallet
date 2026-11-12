"""PostgreSQL objects that live outside the ORM metadata.

``Base.metadata.create_all`` builds the tables, but three ledger/reliability
invariants exist only as raw DDL:

* the partial unique index that keeps one *pending* settlement batch per
  member pair (migration 029),
* the trigger that keeps ``notifications.has_pending`` in sync, and its
  partial index (migration 033).

A database bootstrapped with ``create_all`` + ``alembic stamp head`` (the
fresh-database path of ``scripts/setup_db.py``) therefore claims to be fully
migrated while missing them. Both the bootstrap script and migration 044 run
the statements below, so either path converges on the same schema.

Everything here is idempotent: it is safe to run on a fresh database, a
long-lived one, and twice in a row.
"""

from __future__ import annotations

#: Collapse duplicate pending batches (oldest wins) before asserting uniqueness.
SETTLEMENT_PENDING_PAIR_DEDUPE = """
WITH ranked AS (
    SELECT id,
           ROW_NUMBER() OVER (
               PARTITION BY tenant_id, from_member_id, to_member_id
               ORDER BY created_at
           ) AS rn
    FROM settlement_batches
    WHERE status = 'pending'
)
UPDATE settlement_batches b
SET status = 'cancelled'
FROM ranked r
WHERE b.id = r.id AND r.rn > 1
"""

SETTLEMENT_PENDING_PAIR_INDEX = (
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_settlement_batches_pending_pair "
    "ON settlement_batches (tenant_id, from_member_id, to_member_id) "
    "WHERE status = 'pending'"
)

NOTIFICATIONS_PENDING_FUNCTION = """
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

NOTIFICATIONS_PENDING_TRIGGER_DROP = (
    "DROP TRIGGER IF EXISTS trg_notifications_has_pending ON notifications"
)

NOTIFICATIONS_PENDING_TRIGGER = """
CREATE TRIGGER trg_notifications_has_pending
  BEFORE INSERT OR UPDATE OF delivery_status ON notifications
  FOR EACH ROW
  EXECUTE FUNCTION notifications_sync_has_pending();
"""

NOTIFICATIONS_PENDING_INDEX = (
    "CREATE INDEX IF NOT EXISTS ix_notifications_pending_any "
    "ON notifications (created_at) "
    "WHERE has_pending"
)


def invariant_statements() -> list[str]:
    """The DDL to apply, in dependency order.

    ``has_pending`` must exist before the trigger is created, and the
    duplicate rows must be collapsed before the unique index can be built.
    """
    return [
        SETTLEMENT_PENDING_PAIR_DEDUPE,
        SETTLEMENT_PENDING_PAIR_INDEX,
        NOTIFICATIONS_PENDING_FUNCTION,
        NOTIFICATIONS_PENDING_TRIGGER_DROP,
        NOTIFICATIONS_PENDING_TRIGGER,
        NOTIFICATIONS_PENDING_INDEX,
    ]
