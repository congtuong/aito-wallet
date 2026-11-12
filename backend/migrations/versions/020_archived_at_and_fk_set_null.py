"""add archived columns to tenant_members and set null FKs

Revision ID: 020_archived_at_and_fk_set_null
Revises: 029_settlement_unique_pending_pair
Create Date: 2026-09-29

Phase 02 of the share-portal matching merge.

Adds:
- tenant_members.archived_at (datetime, nullable, indexed)
- tenant_members.archived_reason (string, nullable)

Alters to ON DELETE SET NULL on every tenant_members FK so deleting (now
soft-deleting) a member never raises IntegrityError. Historical rows
keep their data; the FK column is nulled when the referenced member is
removed.

Note: cash_out_line_splits.member_id also gets SET NULL because it is
the actual foreign key from a line item's split to a member.
"""

from typing import Sequence, Union

from alembic import op


revision: str = "020_archived_at_and_fk_set_null"
down_revision: Union[str, None] = "029_settlement_unique_pending_pair"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Mapping of (table, column) -> new ondelete. Each tuple also stores the
# original constraint name so we can drop and recreate it in upgrade.
_FK_CHANGES = [
    # transfers
    ("transfers", "from_member_id", "transfers_from_member_id_fkey"),
    ("transfers", "to_member_id", "transfers_to_member_id_fkey"),
    ("transfers", "created_by", "transfers_created_by_fkey"),
    # events
    ("events", "created_by_member_id", "events_created_by_member_id_fkey"),
    ("events", "host_paid_by_member_id", "events_host_paid_by_member_id_fkey"),
    # event_votes
    ("event_votes", "voter_member_id", "event_votes_voter_member_id_fkey"),
    ("event_votes", "voter_user_id", "event_votes_voter_user_id_fkey"),
    # cash_outs
    ("cash_outs", "created_by", "cash_outs_created_by_fkey"),
    ("cash_outs", "paid_by", "cash_outs_paid_by_fkey"),
    # cash_out_line_splits
    ("cash_out_line_splits", "member_id", "cash_out_line_splits_member_id_fkey"),
    # settlement_batches
    (
        "settlement_batches",
        "from_member_id",
        "settlement_batches_from_member_id_fkey",
    ),
    ("settlement_batches", "to_member_id", "settlement_batches_to_member_id_fkey"),
    ("settlement_batches", "created_by", "settlement_batches_created_by_fkey"),
    # notifications
    ("notifications", "member_id", "notifications_member_id_fkey"),
    # activity_logs
    ("activity_logs", "member_id", "activity_logs_member_id_fkey"),
    # recurring_cash_outs
    ("recurring_cash_outs", "created_by", "recurring_cash_outs_created_by_fkey"),
    ("recurring_cash_outs", "paid_by", "recurring_cash_outs_paid_by_fkey"),
    # cash_out_notes
    (
        "cash_out_notes",
        "author_member_id",
        "cash_out_notes_author_member_id_fkey",
    ),
]

# Referenced table/column per constraint. Every entry points at
# tenant_members(id) except event_votes.voter_user_id, which stores the
# voting account (users.id) — see 016 and 032. Recreating that constraint
# against tenant_members validates the existing rows and fails on any
# populated pre-020 database.
_FK_TARGETS = {
    ("event_votes", "voter_user_id"): ("users", "id"),
}


def upgrade() -> None:
    # 1) Add archived columns to tenant_members
    op.add_column(
        "tenant_members",
        sa.Column("archived_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "tenant_members",
        sa.Column("archived_reason", sa.String(), nullable=True),
    )
    op.create_index(
        "ix_tenant_members_archived_at",
        "tenant_members",
        ["archived_at"],
        unique=False,
    )

    # 2) Make existing non-nullable FK columns nullable (required for ON
    #    DELETE SET NULL to take effect).
    for table, column, _constraint in _FK_CHANGES:
        op.alter_column(
            table,
            column,
            existing_type=sa.Uuid(),
            nullable=True,
        )

    # 3) Drop and recreate each FK with ondelete=SET NULL.
    for table, column, constraint in _FK_CHANGES:
        target_table, target_column = _FK_TARGETS.get(
            (table, column), ("tenant_members", "id")
        )
        op.drop_constraint(constraint, table, type_="foreignkey")
        op.create_foreign_key(
            constraint,
            table,
            target_table,
            [column],
            [target_column],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    # 1) Restore FKs to default (no ondelete clause).
    for table, column, constraint in reversed(_FK_CHANGES):
        target_table, target_column = _FK_TARGETS.get(
            (table, column), ("tenant_members", "id")
        )
        op.drop_constraint(constraint, table, type_="foreignkey")
        op.create_foreign_key(
            constraint,
            table,
            target_table,
            [column],
            [target_column],
        )

    # 2) Make FK columns non-nullable again. Safe because the rows have
    #    actual member references in normal operation; only archived
    #    members would have been nulled. In a downgrade scenario where
    #    archived members exist with nulled FKs, this will fail — which
    #    is the expected behavior.
    for table, column, _constraint in _FK_CHANGES:
        op.alter_column(
            table,
            column,
            existing_type=sa.Uuid(),
            nullable=False,
        )

    # 3) Drop archived columns
    op.drop_index("ix_tenant_members_archived_at", table_name="tenant_members")
    op.drop_column("tenant_members", "archived_reason")
    op.drop_column("tenant_members", "archived_at")


# Imports placed at module scope for alembic script generation.
import sqlalchemy as sa  # noqa: E402
