"""Add events and event_votes tables.

Revision ID: 016_add_events_tables
Revises: 015_add_cash_out_discounts
Create Date: 2026-09-27
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "016_add_events_tables"
down_revision: Union[str, Sequence[str], None] = (
    "015_add_cash_out_discounts",
    "029_settlement_unique_pending_pair",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("event_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("location", sa.String(length=200), nullable=True),
        sa.Column(
            "created_by_member_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column(
            "host_paid_by_member_id", postgresql.UUID(as_uuid=True), nullable=True
        ),
        sa.Column("cash_out_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="open"
        ),
        sa.Column("voting_closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("converted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["created_by_member_id"], ["tenant_members.id"]),
        sa.ForeignKeyConstraint(["host_paid_by_member_id"], ["tenant_members.id"]),
        sa.ForeignKeyConstraint(["cash_out_id"], ["cash_outs.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_events_tenant_status", "events", ["tenant_id", "status"])
    op.create_index("ix_events_tenant_date", "events", ["tenant_id", "event_date"])
    op.create_index("ix_events_tenant_id", "events", ["tenant_id"])

    op.create_table(
        "event_votes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("voter_member_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("voter_kind", sa.String(length=10), nullable=False),
        sa.Column("voter_name_snapshot", sa.String(length=100), nullable=False),
        sa.Column("voter_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "voted_at",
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
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["voter_member_id"], ["tenant_members.id"]),
        sa.ForeignKeyConstraint(["voter_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "event_id", "voter_member_id", name="uq_event_vote_event_member"
        ),
    )
    op.create_index("ix_event_votes_event", "event_votes", ["event_id"])
    op.create_index(
        "ix_event_votes_voter_member_id", "event_votes", ["voter_member_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_event_votes_voter_member_id", table_name="event_votes")
    op.drop_index("ix_event_votes_event", table_name="event_votes")
    op.drop_table("event_votes")
    op.drop_index("ix_events_tenant_id", table_name="events")
    op.drop_index("ix_events_tenant_date", table_name="events")
    op.drop_index("ix_events_tenant_status", table_name="events")
    op.drop_table("events")
