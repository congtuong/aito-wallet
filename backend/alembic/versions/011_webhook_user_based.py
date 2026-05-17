"""move webhook_secret from tenants to users

Revision ID: 011_webhook_user_based
Revises: 010_add_settlement_paid_amount
Create Date: 2026-05-17

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "011_webhook_user_based"
down_revision: Union[str, None] = "010_add_settlement_paid_amount"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Add webhook_secret to users (idempotent)
    result = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'users' AND column_name = 'webhook_secret'"
        )
    )
    if result.fetchone() is None:
        op.add_column("users", sa.Column("webhook_secret", sa.String(), nullable=True))

        # 2. Migrate: copy tenant webhook_secret to the owner user
        op.execute("""
            UPDATE users SET webhook_secret = t.webhook_secret
            FROM tenant_members tm
            JOIN tenants t ON t.id = tm.tenant_id
            WHERE tm.user_id = users.id AND tm.role = 'owner'
            AND t.webhook_secret IS NOT NULL
        """)

    # 3. Make payment_webhooks.tenant_id nullable
    op.alter_column("payment_webhooks", "tenant_id", nullable=True)

    # 4. Drop webhook_secret from tenants (idempotent)
    result = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'tenants' AND column_name = 'webhook_secret'"
        )
    )
    if result.fetchone() is not None:
        op.drop_column("tenants", "webhook_secret")


def downgrade() -> None:
    conn = op.get_bind()

    # 1. Re-add webhook_secret to tenants (idempotent)
    result = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'tenants' AND column_name = 'webhook_secret'"
        )
    )
    if result.fetchone() is None:
        op.add_column(
            "tenants", sa.Column("webhook_secret", sa.String(), nullable=True)
        )

        # 2. Revert: copy user webhook_secret back to tenant (best-effort)
        op.execute("""
            UPDATE tenants SET webhook_secret = u.webhook_secret
            FROM tenant_members tm
            JOIN users u ON u.id = tm.user_id
            WHERE tm.tenant_id = tenants.id AND tm.role = 'owner'
            AND u.webhook_secret IS NOT NULL
        """)

    # 3. Revert payment_webhooks.tenant_id to NOT NULL
    op.alter_column("payment_webhooks", "tenant_id", nullable=False)

    # 4. Drop webhook_secret from users (idempotent)
    result = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'users' AND column_name = 'webhook_secret'"
        )
    )
    if result.fetchone() is not None:
        op.drop_column("users", "webhook_secret")
