"""client idempotency keys for payment writes

Revision ID: 054_payment_applications
Revises: 053_user_preferred_bank_app

Settlement confirms and manual payments used to be replayable: a retried
partial confirm applied the amount twice, and a retried cash record consumed
more debt. The client now sends ``Idempotency-Key``; this table makes the
claim a single unique insert and stores the first request's result.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "054_payment_applications"
down_revision: str | Sequence[str] | None = "053_user_preferred_bank_app"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "payment_applications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("actor_member_id", sa.Uuid(), nullable=True),
        sa.Column("target_id", sa.Uuid(), nullable=True),
        sa.Column("amount", sa.Integer(), nullable=True),
        sa.Column("result_transfer_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["actor_member_id"], ["tenant_members.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["result_transfer_id"], ["transfers.id"], ondelete="SET NULL"
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "scope",
            "idempotency_key",
            name="uq_payment_applications_tenant_scope_key",
        ),
    )
    op.create_index(
        "ix_payment_applications_tenant_id",
        "payment_applications",
        ["tenant_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_payment_applications_tenant_id", table_name="payment_applications"
    )
    op.drop_table("payment_applications")
