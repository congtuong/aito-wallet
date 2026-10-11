"""Drop the ghost-member pathway at the schema level.

Phase 1 of the ghost deprecation: every ``TenantMember`` is now linked
to a real ``User`` (no more pre-account rows), the per-member ``pin``
column is gone (PIN lives on ``tenants.invite_pin``), and the
``event_votes.voter_kind`` column is gone (every vote is from a
logged-in member).

The deprecation is being rolled out before the first production
release, so we hard-lock ``user_id`` to ``NOT NULL`` rather than
reconcile. If a non-null ``user_id IS NULL`` row exists when this
migration runs, the constraint will refuse and surface the bug
immediately — do not paper it over with a backfill.

Revision ID: 035
Revises: 034
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "035_drop_ghost_pathway"
down_revision = "034_phone_e164_check"
branch_labels = None
depends_on = None


def _preflight() -> int:
    """Count rows that would violate the upcoming NOT NULL constraint.

    Returns 0 in a clean pre-prod install. If the count is non-zero,
    the operator should investigate before re-running; ghosts are
    supposed to be impossible by Phase 1.
    """
    bind = op.get_bind()
    return bind.execute(
        sa.text("SELECT COUNT(*) FROM tenant_members WHERE user_id IS NULL")
    ).scalar_one()


def upgrade() -> None:
    ghosts = _preflight()
    if ghosts:
        raise RuntimeError(
            f"035_drop_ghost_pathway: {ghosts} tenant_members rows have "
            "user_id IS NULL. Ghosts are deprecated; resolve these before "
            "running the migration."
        )

    # 1. Hard lock: every member is linked to a User; drop the
    # per-member ``pin`` column (PIN lives on ``tenants.invite_pin``).
    with op.batch_alter_table("tenant_members") as batch_op:
        batch_op.alter_column("user_id", existing_nullable=True, nullable=False)
        batch_op.drop_column("pin")

    # 2. Voter kind: every vote is from a logged-in member now.
    with op.batch_alter_table("event_votes") as batch_op:
        batch_op.drop_column("voter_kind")


def downgrade() -> None:
    # 1. Re-add the columns. The downgrade is lossy: the dropped
    # values cannot be recovered. ``voter_kind`` defaults to
    # ``'member'`` (the only legal post-deprecation value).
    # ``user_id`` is restored to its pre-deprecation nullable shape.
    with op.batch_alter_table("event_votes") as batch_op:
        batch_op.add_column(
            sa.Column(
                "voter_kind",
                sa.String(length=10),
                nullable=False,
                server_default="member",
            )
        )

    with op.batch_alter_table("tenant_members") as batch_op:
        batch_op.add_column(sa.Column("pin", sa.String(), nullable=True))
        batch_op.alter_column("user_id", existing_nullable=False, nullable=True)
