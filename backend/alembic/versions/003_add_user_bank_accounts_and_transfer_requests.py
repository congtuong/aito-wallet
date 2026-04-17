"""Add user bank accounts and bank transfer requests.

Revision ID: 003_add_user_bank_accounts_and_transfer_requests
Revises: 002_refactor_cash_out_splits_to_line_level
Create Date: 2026-04-17
"""

from alembic import op
import sqlalchemy as sa


revision = "003_add_user_bank_accounts_and_transfer_requests"
down_revision = "002_refactor_cash_out_splits_to_line_level"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("bank_bin", sa.String(), nullable=True))
    op.add_column(
        "users",
        sa.Column("bank_account_number", sa.String(), nullable=True),
    )
    op.add_column(
        "users",
        sa.Column("bank_account_name", sa.String(), nullable=True),
    )

    op.create_table(
        "bank_transfer_requests",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("payer_member_id", sa.UUID(), nullable=False),
        sa.Column("receiver_member_id", sa.UUID(), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("transfer_content", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False, server_default="pending"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["payer_member_id"], ["tenant_members.id"]),
        sa.ForeignKeyConstraint(["receiver_member_id"], ["tenant_members.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_bank_transfer_requests_tenant_id",
        "bank_transfer_requests",
        ["tenant_id"],
    )
    op.create_index(
        "ix_bank_transfer_requests_payer_member_id",
        "bank_transfer_requests",
        ["payer_member_id"],
    )
    op.create_index(
        "ix_bank_transfer_requests_receiver_member_id",
        "bank_transfer_requests",
        ["receiver_member_id"],
    )
    op.create_index(
        "ix_bank_transfer_requests_transfer_content",
        "bank_transfer_requests",
        ["transfer_content"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_bank_transfer_requests_transfer_content",
        table_name="bank_transfer_requests",
    )
    op.drop_index(
        "ix_bank_transfer_requests_receiver_member_id",
        table_name="bank_transfer_requests",
    )
    op.drop_index(
        "ix_bank_transfer_requests_payer_member_id",
        table_name="bank_transfer_requests",
    )
    op.drop_index(
        "ix_bank_transfer_requests_tenant_id",
        table_name="bank_transfer_requests",
    )
    op.drop_table("bank_transfer_requests")

    op.drop_column("users", "bank_account_name")
    op.drop_column("users", "bank_account_number")
    op.drop_column("users", "bank_bin")
