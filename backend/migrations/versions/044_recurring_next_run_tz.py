"""recurring next_run timestamptz + schema invariants that migrations own

Revision ID: 044_recurring_next_run_tz
Revises: 043_user_llm_config
Create Date: 2026-11-11

``recurring_cash_outs.next_run`` was the only business timestamp declared
without ``timezone=True``. The service computes it from ``now_utc()`` (aware),
so every insert — and the worker's ``next_run <= now`` scan — raised
``asyncpg.DataError: can't subtract offset-naive and offset-aware datetimes``
on PostgreSQL. SQLite dropped the tzinfo, which is why the test suite never
saw it.

This revision converts the column to ``timestamptz`` (existing naive values
are interpreted as UTC, matching what the code wrote) and re-applies the two
PostgreSQL-only invariants that a ``create_all`` + ``stamp`` bootstrap skips.
"""

from alembic import op

from courtpay.schema_invariants import invariant_statements

revision: str = "044_recurring_next_run_tz"
down_revision = "043_user_llm_config"
branch_labels = None
depends_on = None


def _is_postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    if not _is_postgres():
        # SQLite/dev boots build the schema from metadata; nothing to alter.
        return

    # Naive values were written as UTC by the service, so this is lossless.
    op.execute(
        "ALTER TABLE recurring_cash_outs "
        "ALTER COLUMN next_run TYPE TIMESTAMP WITH TIME ZONE "
        "USING next_run AT TIME ZONE 'UTC'"
    )

    for statement in invariant_statements():
        op.execute(statement)


def downgrade() -> None:
    if not _is_postgres():
        return
    op.execute(
        "ALTER TABLE recurring_cash_outs "
        "ALTER COLUMN next_run TYPE TIMESTAMP WITHOUT TIME ZONE "
        "USING next_run AT TIME ZONE 'UTC'"
    )
