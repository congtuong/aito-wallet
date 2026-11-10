"""Declare the constant column defaults in the schema as well as in Python.

``discount_amount``, ``status``, ``quantity`` and ``sort_order`` always hold
a constant when the caller does not pass one, and the ORM supplies that
constant in Python (``mapped_column(..., default=0)``). A writer running an
older model — a stale MCP image, a raw INSERT, a backfill script — does not
get the Python default: it sends NULL, and PostgreSQL rejects the whole
statement with ``NotNullViolationError``. That is exactly how a stale
``courtpay-mcp`` image made every agent-created expense fail with an opaque
HTTP 400.

Declaring the same values server-side makes the schema tolerant of a writer
that predates a column, which is what "constant default" means in the first
place. Existing rows already hold non-NULL values, so this only sets the
default for future INSERTs — no table rewrite.

Revision ID: 040_constant_column_defaults
Revises: 039_member_email
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "040_constant_column_defaults"
down_revision = "039_member_email"
branch_labels = None
depends_on = None

# (table, column, SQL literal) — the same constants the ORM applies in Python.
CONSTANT_DEFAULTS: tuple[tuple[str, str, str], ...] = (
    ("cash_outs", "discount_amount", "0"),
    ("cash_outs", "status", "'open'"),
    ("cash_out_line_items", "quantity", "1"),
    ("cash_out_line_items", "discount_amount", "0"),
    ("cash_out_line_items", "sort_order", "0"),
)


def upgrade() -> None:
    for table, column, literal in CONSTANT_DEFAULTS:
        op.alter_column(table, column, server_default=sa.text(literal))


def downgrade() -> None:
    for table, column, _literal in CONSTANT_DEFAULTS:
        op.alter_column(table, column, server_default=None)
