"""add invite_pin to tenants

Revision ID: 012_add_tenant_invite_pin
Revises: 011_webhook_user_based
Create Date: 2026-05-22

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "012_add_tenant_invite_pin"
down_revision: Union[str, None] = "011_webhook_user_based"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    # Add invite_pin to tenants (idempotent check)
    result = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'tenants' AND column_name = 'invite_pin'"
        )
    )
    if result.fetchone() is None:
        op.add_column("tenants", sa.Column("invite_pin", sa.String(), nullable=True))


def downgrade() -> None:
    conn = op.get_bind()

    # Drop invite_pin from tenants (idempotent check)
    result = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'tenants' AND column_name = 'invite_pin'"
        )
    )
    if result.fetchone() is not None:
        op.drop_column("tenants", "invite_pin")
