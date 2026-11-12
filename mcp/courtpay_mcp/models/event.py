"""Event models aligned with the backend schema."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from courtpay_mcp.models.base import Base, BaseMixin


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
    created_by_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=False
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


class EventVote(Base, BaseMixin):
    __tablename__ = "event_votes"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    voter_member_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant_members.id"), nullable=False
    )
    # RSVP answer: 'yes' = attending, 'no' = explicit decline. Replaces the
    # dropped event_votes.voter_kind column (migration 035).
    vote_kind: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="yes"
    )
    voter_name_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    voter_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    voted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
