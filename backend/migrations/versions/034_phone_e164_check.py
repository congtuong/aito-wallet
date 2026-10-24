"""Phone E.164 enforcement.

Adds CHECK constraints to ``users.phone`` and ``tenant_members.phone`` so any
non-NULL value matches the canonical E.164 shape (``+`` followed by 8–15
digits). The ORM-level ``@validates`` already normalises through
``to_e164``; the constraint is defence-in-depth against raw SQL writes and
back-fills that bypass SQLAlchemy event hooks.

Data step: every pre-existing non-NULL phone is run through the same
``to_e164`` the application uses. Anything that does not parse as a valid
VN number is NULLed. This is a one-shot back-fill — once 034 lands, future
writes are guarded by both ``@validates`` and the CHECK.

The constraint adds are wrapped in ``DO $$ ... IF NOT EXISTS`` so re-running
a half-applied migration is safe.

Revision ID: 034
Revises: 033
"""

from __future__ import annotations

from alembic import op
from sqlalchemy import text as sa_text

revision = "034_phone_e164_check"
down_revision = "033_notification_delivery_status"
branch_labels = None
depends_on = None


_PHONE_E164 = "phone IS NULL OR phone ~ '^\\+[0-9]{8,15}$'"

_TABLES = ("users", "tenant_members")


def _normalize_table(conn, table: str) -> int:
    """Apply ``to_e164`` to every non-NULL phone in *table*.

    Returns the number of rows updated. Uses the same normalizer as the
    ORM ``@validates`` so on-disk format matches application behaviour.
    """
    # Lazy import: ``app.utils`` is available at migration run time (env.py
    # imports ``app.models.base`` at the top), but keeping the import here
    # avoids surprising alembic during offline ``--sql`` generation.
    from courtpay.utils.phone import to_e164

    # `table` comes from the _TABLES constant above, never user input.
    rows = conn.execute(
        sa_text(f"SELECT id, phone FROM {table} WHERE phone IS NOT NULL")  # nosec B608
    ).fetchall()
    updated = 0
    for row in rows:
        normalized = to_e164(row.phone)
        if normalized == row.phone:
            continue
        conn.execute(
            sa_text(f"UPDATE {table} SET phone = :phone WHERE id = :id"),  # nosec B608
            {"phone": normalized, "id": row.id},
        )
        updated += 1
    return updated


def _add_constraint_if_missing(conn, constraint: str, table: str) -> None:
    """Idempotent ``ADD CONSTRAINT`` — safe if 034 was previously half-applied."""
    conn.execute(
        sa_text(
            "DO $$ BEGIN "  # nosec B608
            f"IF NOT EXISTS (SELECT 1 FROM pg_constraint "
            f"WHERE conname = '{constraint}') THEN "
            f"ALTER TABLE {table} ADD CONSTRAINT {constraint} "
            f"CHECK ({_PHONE_E164}); "
            "END IF; "
            "END $$"
        )
    )


def upgrade() -> None:
    bind = op.get_bind()
    counts = {table: _normalize_table(bind, table) for table in _TABLES}
    if any(counts.values()):
        print(f"phone_e164: normalized {counts}")
    for table in _TABLES:
        _add_constraint_if_missing(bind, f"ck_{table}_phone_e164", table)


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(
        sa_text("ALTER TABLE users DROP CONSTRAINT IF EXISTS ck_users_phone_e164")
    )
    bind.execute(
        sa_text(
            "ALTER TABLE tenant_members DROP CONSTRAINT IF EXISTS "
            "ck_tenant_members_phone_e164"
        )
    )
