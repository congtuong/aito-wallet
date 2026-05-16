"""add settlement batches

Revision ID: 009_settlement_batches
Revises: 008_multi_tenant_tg
Create Date: 2026-05-15

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "009_settlement_batches"
down_revision: Union[str, None] = "008_multi_tenant_tg"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "settlement_batches",
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("from_member_id", sa.Uuid(), nullable=False),
        sa.Column("to_member_id", sa.Uuid(), nullable=False),
        sa.Column("total_amount", sa.Integer(), nullable=False),
        sa.Column("transfer_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("bank_config_id", sa.Uuid(), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["from_member_id"], ["tenant_members.id"]),
        sa.ForeignKeyConstraint(["to_member_id"], ["tenant_members.id"]),
        sa.ForeignKeyConstraint(["bank_config_id"], ["bank_configs.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["tenant_members.id"]),
    )
    op.create_index(
        op.f("ix_settlement_batches_tenant_id"),
        "settlement_batches",
        ["tenant_id"],
    )
    op.create_index(
        op.f("ix_settlement_batches_from_member_id"),
        "settlement_batches",
        ["from_member_id"],
    )
    op.create_index(
        op.f("ix_settlement_batches_to_member_id"),
        "settlement_batches",
        ["to_member_id"],
    )
    op.create_index(
        op.f("ix_settlement_batches_status"),
        "settlement_batches",
        ["status"],
    )

    # Partial unique index: at most 1 pending batch per (tenant, from_member, to_member)
    op.execute(
        "CREATE UNIQUE INDEX uq_settlement_batches_pending_pair "
        "ON settlement_batches (tenant_id, from_member_id, to_member_id) "
        "WHERE status = 'pending'"
    )

    op.create_table(
        "settlement_batch_transfers",
        sa.Column("settlement_batch_id", sa.Uuid(), nullable=False),
        sa.Column("transfer_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("settlement_batch_id", "transfer_id"),
        sa.ForeignKeyConstraint(
            ["settlement_batch_id"],
            ["settlement_batches.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["transfer_id"],
            ["transfers.id"],
            ondelete="CASCADE",
        ),
    )


def downgrade() -> None:
    op.drop_table("settlement_batch_transfers")
    op.execute("DROP INDEX IF EXISTS uq_settlement_batches_pending_pair")
    op.drop_index(op.f("ix_settlement_batches_status"), table_name="settlement_batches")
    op.drop_index(
        op.f("ix_settlement_batches_to_member_id"), table_name="settlement_batches"
    )
    op.drop_index(
        op.f("ix_settlement_batches_from_member_id"), table_name="settlement_batches"
    )
    op.drop_index(
        op.f("ix_settlement_batches_tenant_id"), table_name="settlement_batches"
    )
    op.drop_table("settlement_batches")
