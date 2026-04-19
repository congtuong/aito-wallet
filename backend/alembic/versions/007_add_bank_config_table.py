"""add bank_config table

Revision ID: 007_add_bank_config_table
Revises: 006_add_split_id_to_transfers
Create Date: 2026-04-19
"""

from alembic import op
import sqlalchemy as sa


revision = "007_add_bank_config_table"
down_revision = "006_add_split_id_to_transfers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bank_configs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("tenants.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("bank_bin", sa.String(10), nullable=False),
        sa.Column("bank_name", sa.String(200), nullable=False),
        sa.Column("bank_short_name", sa.String(50), nullable=False),
        sa.Column("bank_account_number", sa.String(30), nullable=False),
        sa.Column("bank_account_name", sa.String(200), nullable=False),
        sa.Column(
            "is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("label", sa.String(100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_table("bank_configs")
