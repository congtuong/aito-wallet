"""Add an optional email identifier to member rows.

A ghost may be created with a phone OR an email. The email is stored
canonical (trimmed, lower-cased) and is unique among active members of a
tenant, mirroring the phone rule. Both keys are tried when an account
joins and the ghost rows are matched.

Revision ID: 039_member_email
Revises: 038_unique_member_phone
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "039_member_email"
down_revision = "038_unique_member_phone"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "tenant_members",
        sa.Column("email", sa.String(), nullable=True),
    )
    op.create_index(
        "ix_tenant_members_email",
        "tenant_members",
        ["email"],
        unique=False,
    )
    op.create_index(
        "uq_tenant_members_tenant_email",
        "tenant_members",
        ["tenant_id", "email"],
        unique=True,
        postgresql_where=sa.text("archived_at IS NULL AND email IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_tenant_members_tenant_email", table_name="tenant_members"
    )
    op.drop_index("ix_tenant_members_email", table_name="tenant_members")
    op.drop_column("tenant_members", "email")
