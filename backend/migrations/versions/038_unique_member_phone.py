"""Make the member's phone unique inside its tenant.

The phone is the member's identifier: it is what they type at the group's
shared portal link, and it is what links a ghost row to the account they
create on first sign-in. Two members of one group sharing a phone would
make the reader unable to tell which one is signing in.

The service already refuses a duplicate (``_assert_phone_available``), but
that check is not atomic. This puts the rule in the database, where a race
cannot slip past it.

Rows that already collide are resolved by clearing the phone on the later
ones — they keep their row, their PIN and their per-member link; the
admin can give them a phone from the member edit form, and the member list
flags them. Archiving them would be a bigger change than the data
warrants.

Revision ID: 038_unique_member_phone
Revises: 037_ghost_restore
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "038_unique_member_phone"
down_revision = "037_ghost_restore"
branch_labels = None
depends_on = None


def _clear_duplicate_phones() -> int:
    """Clear the phone on every row that collides inside its tenant.

    Keeps the oldest row of each colliding pair — the one a member is
    most likely to already be using.
    """
    bind = op.get_bind()
    # Keep one row per colliding (tenant, phone): the oldest by join time.
    # Postgres has no min() over uuid, so the keeper is picked with a
    # correlated subquery on the join time instead.
    duplicates = bind.execute(
        sa.text(
            """
            SELECT m.id FROM tenant_members m
            WHERE m.phone IS NOT NULL AND m.archived_at IS NULL
              AND EXISTS (
                SELECT 1 FROM tenant_members other
                WHERE other.tenant_id = m.tenant_id
                  AND other.phone = m.phone
                  AND other.archived_at IS NULL
                  AND (other.joined_at, other.id) < (m.joined_at, m.id)
              )
            """
        )
    ).fetchall()
    if not duplicates:
        return 0
    for (member_id,) in duplicates:
        bind.execute(
            sa.text("UPDATE tenant_members SET phone = NULL WHERE id = :id"),
            {"id": member_id},
        )
    return len(duplicates)


def upgrade() -> None:
    _clear_duplicate_phones()
    op.create_index(
        "uq_tenant_members_tenant_phone",
        "tenant_members",
        ["tenant_id", "phone"],
        unique=True,
        postgresql_where=sa.text("archived_at IS NULL AND phone IS NOT NULL"),
        sqlite_where=sa.text("archived_at IS NULL AND phone IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_tenant_members_tenant_phone", table_name="tenant_members")
