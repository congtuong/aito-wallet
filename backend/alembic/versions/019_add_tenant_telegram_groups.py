"""Add tenant_telegram_groups + tenant_group_link_tokens tables.

Tenant ↔ Telegram group linkage for push notifications. Multi-group per
tenant (UNIQUE composite on tenant_id, telegram_chat_id). Link uses a
single-use 10-minute token generated in web Settings, consumed by the
`/link_group` Telegram command.

Revision ID: 019_add_tenant_telegram_groups
Revises: 018_add_tenant_share_token
Create Date: 2026-09-29
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "019_add_tenant_telegram_groups"
down_revision: Union[str, None] = "018_add_tenant_share_token"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tenant_telegram_groups",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("telegram_chat_id", sa.String(length=64), nullable=False),
        sa.Column("telegram_chat_title", sa.String(length=255), nullable=True),
        sa.Column(
            "linked_by_user_id", postgresql.UUID(as_uuid=True), nullable=True
        ),
        sa.Column(
            "linked_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["linked_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        # Composite UNIQUE: one tenant cannot link same chat twice;
        # cross-tenant same-chat allowed at DB level (enforced in app).
        sa.UniqueConstraint(
            "tenant_id", "telegram_chat_id", name="uq_tenant_telegram_group_tenant_chat"
        ),
    )
    op.create_index(
        "ix_tenant_telegram_groups_tenant_id",
        "tenant_telegram_groups",
        ["tenant_id"],
        unique=False,
    )
    op.create_index(
        "ix_tenant_telegram_groups_chat_id",
        "tenant_telegram_groups",
        ["telegram_chat_id"],
        unique=False,
    )

    op.create_table(
        "tenant_group_link_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token", sa.String(length=128), nullable=False),
        sa.Column(
            "created_by_user_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token", name="uq_tenant_group_link_tokens_token"),
    )
    op.create_index(
        "ix_tenant_group_link_tokens_tenant_id",
        "tenant_group_link_tokens",
        ["tenant_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_tenant_group_link_tokens_tenant_id", table_name="tenant_group_link_tokens"
    )
    op.drop_table("tenant_group_link_tokens")

    op.drop_index(
        "ix_tenant_telegram_groups_chat_id", table_name="tenant_telegram_groups"
    )
    op.drop_index(
        "ix_tenant_telegram_groups_tenant_id", table_name="tenant_telegram_groups"
    )
    op.drop_table("tenant_telegram_groups")
