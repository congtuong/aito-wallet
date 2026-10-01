"""add used_at to telegram link tokens

Revision ID: 022_add_used_at
Revises: 019_add_tenant_telegram_groups, 021_member_search_indexes
Create Date: 2026-09-29 18:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "022_add_used_at"
down_revision: Union[str, Sequence[str], None] = (
    "019_add_tenant_telegram_groups",
    "021_member_search_indexes",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "telegram_link_tokens",
        sa.Column("used_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        op.f("ix_telegram_link_tokens_used_at"),
        "telegram_link_tokens",
        ["used_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_telegram_link_tokens_used_at"),
        table_name="telegram_link_tokens",
    )
    op.drop_column("telegram_link_tokens", "used_at")
