"""Identify the merchant account on each payment webhook, and dedupe on it.

SePay's webhook contract says the payload ``id`` never changes across retries
or manual replays, and asks merchants to enforce uniqueness on it. The
previous read-then-write check loses that race, so a concurrent double
delivery could credit twice.

The unique key is scoped to the merchant account: webhook ids are unique per
SePay account, and two merchants legitimately both receive transaction
``92704``. Existing rows keep ``user_id`` NULL (their owner cannot be derived
from the stored payload), and NULLs do not collide in a partial unique index.

Revision ID: 042_payment_webhook_dedupe
Revises: 041_cash_out_approvals
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "042_payment_webhook_dedupe"
down_revision = "041_cash_out_approvals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "payment_webhooks",
        sa.Column("user_id", sa.UUID(), nullable=True),
    )
    op.create_foreign_key(
        "fk_payment_webhooks_user_id",
        "payment_webhooks",
        "users",
        ["user_id"],
        ["id"],
    )
    op.create_index(
        "ix_payment_webhooks_user_id",
        "payment_webhooks",
        ["user_id"],
    )
    op.create_index(
        "uq_payment_webhooks_user_provider_txn",
        "payment_webhooks",
        ["user_id", "provider", "provider_transaction_id"],
        unique=True,
        postgresql_where=sa.text("provider_transaction_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_payment_webhooks_user_provider_txn", "payment_webhooks")
    op.drop_index("ix_payment_webhooks_user_id", "payment_webhooks")
    op.drop_constraint("fk_payment_webhooks_user_id", "payment_webhooks", "foreignkey")
    op.drop_column("payment_webhooks", "user_id")
