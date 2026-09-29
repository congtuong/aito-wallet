"""set null on cashout delete for transfers

Revision ID: 028_set_null_on_cashout_delete
Revises: 027_add_transfer_paid_amount
Create Date: 2026-06-21

Allows deleting an open cash-out even when pending transfers reference it.
Pending transfers become standalone (cash_out_id = NULL) instead of blocking
the delete via FK RESTRICT.
"""

from typing import Sequence, Union

from alembic import op


revision: str = "028_set_null_on_cashout_delete"  # pragma: allowlist secret
down_revision: Union[str, None] = (
    "027_add_transfer_paid_amount"  # pragma: allowlist secret
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "transfers_cash_out_id_fkey",
        "transfers",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "transfers_cash_out_id_fkey",
        "transfers",
        "cash_outs",
        ["cash_out_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "transfers_cash_out_id_fkey",
        "transfers",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "transfers_cash_out_id_fkey",
        "transfers",
        "cash_outs",
        ["cash_out_id"],
        ["id"],
    )
