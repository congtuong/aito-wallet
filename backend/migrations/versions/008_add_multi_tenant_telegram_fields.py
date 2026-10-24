"""add multi-tenant telegram fields

Revision ID: 008_multi_tenant_tg
Revises: 026_add_notif_metadata_to_notifications
Create Date: 2026-05-03

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "008_multi_tenant_tg"
down_revision: Union[str, None] = "026_add_notif_metadata_to_notifications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # TelegramLink: add active context columns
    op.add_column(
        "telegram_links", sa.Column("active_tenant_id", sa.Uuid(), nullable=True)
    )
    op.add_column(
        "telegram_links", sa.Column("active_session_id", sa.Uuid(), nullable=True)
    )
    op.create_index(
        op.f("ix_telegram_links_active_tenant_id"),
        "telegram_links",
        ["active_tenant_id"],
    )
    op.create_index(
        op.f("ix_telegram_links_active_session_id"),
        "telegram_links",
        ["active_session_id"],
    )

    # AgentSession: add name column
    op.add_column("agent_sessions", sa.Column("name", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("agent_sessions", "name")
    op.drop_index(
        op.f("ix_telegram_links_active_session_id"), table_name="telegram_links"
    )
    op.drop_index(
        op.f("ix_telegram_links_active_tenant_id"), table_name="telegram_links"
    )
    op.drop_column("telegram_links", "active_session_id")
    op.drop_column("telegram_links", "active_tenant_id")
