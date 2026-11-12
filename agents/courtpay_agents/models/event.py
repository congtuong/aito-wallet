"""Event models mirror for the agents service.

The agents service queries the shared Postgres instance to render read-only
Telegram views. The schema is owned by the backend (alembic), so FK
constraints to `tenants.id` / `tenant_members.id` / `users.id` are omitted
here — we use plain UUID columns instead. Composite indexes and
unique constraints are likewise inferred at the backend layer.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_agents.models.base import Base, BaseMixin


class Event(Base, BaseMixin):
    __tablename__ = "events"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    end_time: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_by_member_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(), nullable=True
    )
    host_paid_by_member_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(), nullable=True
    )
    cash_out_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
    voting_closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    converted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        Index("ix_events_tenant_status", "tenant_id", "status"),
        Index("ix_events_tenant_start", "tenant_id", "start_time"),
    )


class EventVote(Base, BaseMixin):
    __tablename__ = "event_votes"

    event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), nullable=False
    )
    voter_member_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(), nullable=True
    )
    # RSVP answer: 'yes' = attending, 'no' = explicit decline. Replaces the
    # dropped event_votes.voter_kind column (migration 035).
    vote_kind: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="yes"
    )
    voter_name_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    voter_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(), nullable=True
    )
    voted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "event_id", "voter_member_id", name="uq_event_vote_event_member"
        ),
        Index("ix_event_votes_event", "event_id"),
    )
