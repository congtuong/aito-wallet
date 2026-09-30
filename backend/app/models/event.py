"""Event planning + vote models.

An event is a planned activity that lets tenant members and ghost guests
RSVP before the cost is committed. Once voting closes, the host can
convert the event into a CashOut with the voter pool as participants.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, BaseMixin

if TYPE_CHECKING:
    pass


class Event(Base, BaseMixin):
    __tablename__ = "events"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id"), index=True, nullable=False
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
        ForeignKey("tenant_members.id"), nullable=True
    )
    host_paid_by_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    cash_out_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cash_outs.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
    voting_closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    converted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    votes: Mapped[list["EventVote"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="EventVote.voted_at",
    )

    __table_args__ = (
        Index("ix_events_tenant_status", "tenant_id", "status"),
        Index("ix_events_tenant_start", "tenant_id", "start_time"),
    )


class EventVote(Base, BaseMixin):
    __tablename__ = "event_votes"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    voter_member_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=True
    )
    voter_kind: Mapped[str] = mapped_column(String(10), nullable=False)
    voter_name_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    voter_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    # RSVP answer: 'yes' = attending, 'no' = explicit decline. Defaults to
    # 'yes' for legacy rows that pre-date this column.
    vote_kind: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="yes"
    )
    voted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    event: Mapped[Event] = relationship(back_populates="votes")

    __table_args__ = (
        UniqueConstraint(
            "event_id", "voter_member_id", name="uq_event_vote_event_member"
        ),
        Index("ix_event_votes_event", "event_id"),
        Index("ix_event_votes_event_kind", "event_id", "vote_kind"),
    )
