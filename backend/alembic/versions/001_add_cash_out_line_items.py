"""Add cash_out_line_items table

Revision ID: 001_add_cash_out_line_items
Revises:
Create Date: 2026-04-13
"""
from alembic import op
import sqlalchemy as sa


revision = "001_add_cash_out_line_items"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cash_out_line_items",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("cash_out_id", sa.UUID(), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("unit_price", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["cash_out_id"], ["cash_outs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_cash_out_line_items_cash_out_id",
        "cash_out_line_items",
        ["cash_out_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "idx_cash_out_line_items_cash_out_id", table_name="cash_out_line_items"
    )
    op.drop_table("cash_out_line_items")
