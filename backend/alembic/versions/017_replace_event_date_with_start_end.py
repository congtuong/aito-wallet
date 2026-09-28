"""Replace events.event_date with start_time + end_time columns.

Revision ID: 017_replace_event_date
Revises: 016_add_events_tables
Create Date: 2026-09-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "017_replace_event_date"
down_revision: Union[str, None] = "016_add_events_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("ix_events_tenant_date", table_name="events")
    op.add_column(
        "events",
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "events",
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
    )
    # Backfill any rows that had event_date set so the new fields aren't dropped
    op.execute("UPDATE events SET start_time = event_date WHERE event_date IS NOT NULL")
    op.drop_column("events", "event_date")
    op.create_index(
        "ix_events_tenant_start", "events", ["tenant_id", "start_time"]
    )


def downgrade() -> None:
    op.drop_index("ix_events_tenant_start", table_name="events")
    op.add_column(
        "events",
        sa.Column("event_date", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        "UPDATE events SET event_date = start_time WHERE start_time IS NOT NULL"
    )
    op.drop_column("events", "end_time")
    op.drop_column("events", "start_time")
    op.create_index(
        "ix_events_tenant_date", "events", ["tenant_id", "event_date"]
    )
