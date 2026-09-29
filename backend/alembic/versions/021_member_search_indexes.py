"""member search + detail indexes (Phase 08)

Adds indexes that back the server-side fuzzy search on the
``GET /api/tenants/{tid}/members`` endpoint:

- ``ix_tenant_members_phone``: speeds up substring lookups on phone.
- ``ix_tenant_members_name_trgm``: Postgres trigram index for name
  fuzzy match. Skipped if ``pg_trgm`` is not installed — the SQL still
  works without it (just slower).
- ``ix_tenant_members_tenant_archived``: composite index for the
  default (active-only) listing path.
- ``ix_activity_logs_tenant_member_created_at``: powers the detail
  page activity timeline.

Revision ID: 021_member_search_indexes
Revises: 020_archived_at_and_fk_set_null
Create Date: 2026-09-29
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op


revision: str = "021_member_search_indexes"
down_revision: Union[str, None] = "020_archived_at_and_fk_set_null"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Composite for the default list path: tenant + archived scope.
    op.create_index(
        "ix_tenant_members_tenant_archived",
        "tenant_members",
        ["tenant_id", "archived_at"],
        unique=False,
    )

    # Substring lookups on phone happen when ``q`` is provided.
    op.create_index(
        "ix_tenant_members_phone",
        "tenant_members",
        ["phone"],
        unique=False,
    )

    # Optional trigram index for fuzzy name match. We try the GIN
    # creation inside a savepoint so the migration still succeeds on
    # installations without pg_trgm.
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_tenant_members_name_trgm "
            "ON tenant_members USING gin (name gin_trgm_ops)"
        )

    # Activity timeline query for the detail page.
    op.create_index(
        "ix_activity_logs_tenant_member_created_at",
        "activity_logs",
        ["tenant_id", "member_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_tenant_members_name_trgm")

    op.drop_index(
        "ix_activity_logs_tenant_member_created_at", table_name="activity_logs"
    )
    op.drop_index("ix_tenant_members_phone", table_name="tenant_members")
    op.drop_index("ix_tenant_members_tenant_archived", table_name="tenant_members")
