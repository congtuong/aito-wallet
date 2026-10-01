"""fix event_votes.voter_user_id FK to reference users.id

Revision ID: 032_fix_vote_user_fk
Revises: 031_event_vote_kind
Create Date: 2026-09-30

Migration 020 (archived_at_and_fk_set_null) blanket-recast every FK in
its list to point at `tenant_members(id)` so archived-member deletes
null cleanly. That list included `event_votes.voter_user_id`, which
should have kept its original target `users.id` — the column stores the
cast vote's account user, not a tenant member.

Effect of the bug: every cast_vote insert/update raised
asyncpg.exceptions.ForeignKeyViolationError against `tenant_members`,
even though the value written (`voter_member.user_id`) was a perfectly
valid `users.id` value.

This migration drops `event_votes_voter_user_id_fkey` and recreates it
against `users(id)` with `ondelete=SET NULL` (the soft-delete intent is
preserved: deleting the user nulls the column instead of cascading).

`voter_member_id` is left alone — its FK to `tenant_members(id)` is
correct.
"""

from typing import Sequence, Union

from alembic import op


revision: str = "032_fix_vote_user_fk"
down_revision: Union[str, Sequence[str], None] = "031_event_vote_kind"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_TABLE = "event_votes"
_COLUMN = "voter_user_id"
_CONSTRAINT = "event_votes_voter_user_id_fkey"


def upgrade() -> None:
    op.drop_constraint(_CONSTRAINT, _TABLE, type_="foreignkey")
    op.create_foreign_key(
        _CONSTRAINT,
        _TABLE,
        "users",
        [_COLUMN],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    # Returns the FK to the post-020 state (the wrong-but-known state),
    # matching 020's upgrade output.
    op.drop_constraint(_CONSTRAINT, _TABLE, type_="foreignkey")
    op.create_foreign_key(
        _CONSTRAINT,
        _TABLE,
        "tenant_members",
        [_COLUMN],
        ["id"],
        ondelete="SET NULL",
    )
