"""Refactor cash out splits to line level.

Revision ID: 002_refactor_cash_out_splits_to_line_level
Revises: 001_add_cash_out_line_items
Create Date: 2026-04-16
"""

from alembic import op
import sqlalchemy as sa


revision = "002_refactor_cash_out_splits_to_line_level"
down_revision = "001_add_cash_out_line_items"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Dev-only destructive reset for cash-out-related data before reshaping the schema.
    op.execute("DELETE FROM cash_out_notes")
    op.execute("DELETE FROM recurring_cash_outs")
    op.execute("DELETE FROM cash_out_line_items")
    op.execute("DELETE FROM cash_outs")

    op.create_table(
        "cash_out_line_splits",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("cash_out_line_item_id", sa.UUID(), nullable=False),
        sa.Column("member_id", sa.UUID(), nullable=False),
        sa.Column("share_amount", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["cash_out_line_item_id"],
            ["cash_out_line_items.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["member_id"], ["tenant_members.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_cash_out_line_splits_line_item_id",
        "cash_out_line_splits",
        ["cash_out_line_item_id"],
    )
    op.create_index(
        "idx_cash_out_line_splits_member_id",
        "cash_out_line_splits",
        ["member_id"],
    )

    op.drop_table("cash_out_participants")
    op.drop_column("cash_outs", "split_type")

    op.add_column(
        "recurring_cash_outs",
        sa.Column("line_items", sa.Text(), nullable=False, server_default="[]"),
    )
    op.drop_column("recurring_cash_outs", "custom_splits")
    op.drop_column("recurring_cash_outs", "participant_ids")
    op.drop_column("recurring_cash_outs", "split_type")


def downgrade() -> None:
    op.add_column(
        "recurring_cash_outs",
        sa.Column("split_type", sa.String(), nullable=False, server_default="equal"),
    )
    op.add_column(
        "recurring_cash_outs",
        sa.Column("participant_ids", sa.Text(), nullable=False, server_default="[]"),
    )
    op.add_column(
        "recurring_cash_outs",
        sa.Column("custom_splits", sa.Text(), nullable=True),
    )
    op.drop_column("recurring_cash_outs", "line_items")

    op.add_column(
        "cash_outs",
        sa.Column("split_type", sa.String(), nullable=False, server_default="equal"),
    )

    op.create_table(
        "cash_out_participants",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("cash_out_id", sa.UUID(), nullable=False),
        sa.Column("member_id", sa.UUID(), nullable=False),
        sa.Column("share_amount", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["cash_out_id"], ["cash_outs.id"]),
        sa.ForeignKeyConstraint(["member_id"], ["tenant_members.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_cash_out_participants_cash_out_id",
        "cash_out_participants",
        ["cash_out_id"],
    )
    op.create_index(
        "ix_cash_out_participants_member_id",
        "cash_out_participants",
        ["member_id"],
    )

    op.drop_index(
        "idx_cash_out_line_splits_member_id", table_name="cash_out_line_splits"
    )
    op.drop_index(
        "idx_cash_out_line_splits_line_item_id", table_name="cash_out_line_splits"
    )
    op.drop_table("cash_out_line_splits")
