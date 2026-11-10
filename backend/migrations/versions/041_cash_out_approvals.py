"""Participant approvals for a cash-out.

A cash-out is created ``pending_approval`` and only closes when a strict
majority of its positive-share members approve (or an admin overrides).
New rows inserted by a writer that predates the change get the pending
default, so an older MCP image cannot create an already-open expense.

Legacy ``open`` rows are left untouched: they predate the approval model and
remain closable by their payer or an admin, exactly as before.

Revision ID: 041_cash_out_approvals
Revises: 040_constant_column_defaults
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "041_cash_out_approvals"
down_revision = "040_constant_column_defaults"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cash_out_approvals",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("cash_out_id", sa.UUID(), nullable=False),
        sa.Column("member_id", sa.UUID(), nullable=False),
        sa.Column("decision", sa.String(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["cash_out_id"], ["cash_outs.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["member_id"], ["tenant_members.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "cash_out_id", "member_id", name="uq_cash_out_approvals_member"
        ),
    )
    op.create_index(
        "ix_cash_out_approvals_cash_out_id",
        "cash_out_approvals",
        ["cash_out_id"],
    )
    op.create_index(
        "ix_cash_out_approvals_member_id",
        "cash_out_approvals",
        ["member_id"],
    )
    # New writes default to the approval gate; legacy rows keep their status.
    op.alter_column(
        "cash_outs",
        "status",
        server_default=sa.text("'pending_approval'"),
    )


def downgrade() -> None:
    op.alter_column(
        "cash_outs",
        "status",
        server_default=sa.text("'open'"),
    )
    op.drop_index("ix_cash_out_approvals_member_id", table_name="cash_out_approvals")
    op.drop_index(
        "ix_cash_out_approvals_cash_out_id", table_name="cash_out_approvals"
    )
    op.drop_table("cash_out_approvals")
