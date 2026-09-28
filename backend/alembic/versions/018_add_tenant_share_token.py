"""Add tenants.share_token column for iCal feed subscription URLs.

Revision ID: 018_add_tenant_share_token
Revises: 017_replace_event_date
Create Date: 2026-09-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID


revision: str = "018_add_tenant_share_token"
down_revision: Union[str, None] = "017_replace_event_date"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tenants",
        sa.Column(
            "share_token",
            UUID(as_uuid=True),
            nullable=True,
            unique=True,
        ),
    )
    op.create_index(
        "ix_tenants_share_token", "tenants", ["share_token"], unique=True
    )
    # Backfill any existing tenants with a stable per-row share_token.
    op.execute(
        "UPDATE tenants SET share_token = gen_random_uuid() "
        "WHERE share_token IS NULL"
    )


def downgrade() -> None:
    op.drop_index("ix_tenants_share_token", table_name="tenants")
    op.drop_column("tenants", "share_token")
