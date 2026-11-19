"""Vote casting / retraction logic for events."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.event import Event, EventVote
from courtpay.models.tenant_member import TenantMember
from courtpay.shared.time import now_utc


async def _settle_rsvp_notification(
    db: AsyncSession, member_id: uuid.UUID, event_id: uuid.UUID
) -> None:
    """The member answered: their RSVP links are spent and the card is read."""
    from courtpay.services.notifications.actions.store import settle_for_member

    await settle_for_member(db, member_id, "event", event_id)


async def cast_vote(
    db: AsyncSession,
    *,
    event_id: uuid.UUID,
    voter_member: TenantMember,
    vote_kind: Literal["yes", "no"] = "yes",
    notification_id: uuid.UUID | None = None,
) -> EventVote:
    """Insert a vote row; idempotent on duplicate (event_id, voter_member_id).

    If the voter already has a row, flip its `vote_kind` to the new answer
    instead of inserting a duplicate.

    Every vote is from a logged-in member. Callers pass ``vote_kind``
    directly.
    """
    stmt = select(Event).where(Event.id == event_id)
    event = (await db.execute(stmt)).scalar_one_or_none()
    if not event or event.tenant_id != voter_member.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )
    if event.status != "open":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Voting closed"
        )

    if notification_id is not None:
        from courtpay.services.notifications.actions.store import (
            guard_notification_action,
        )

        await guard_notification_action(
            db,
            notification_id=notification_id,
            member_id=voter_member.id,
            target_type="event",
            target_id=event_id,
        )

    existing_stmt = select(EventVote).where(
        EventVote.event_id == event_id,
        EventVote.voter_member_id == voter_member.id,
    )
    existing = (await db.execute(existing_stmt)).scalar_one_or_none()
    if existing:
        existing.vote_kind = vote_kind
        existing.voted_at = now_utc()
        await db.flush()
        await db.refresh(existing)
        await _settle_rsvp_notification(db, voter_member.id, event_id)
        return existing

    vote = EventVote(
        event_id=event_id,
        voter_member_id=voter_member.id,
        voter_name_snapshot=voter_member.name,
        voter_user_id=voter_member.user_id,
        vote_kind=vote_kind,
    )
    db.add(vote)
    await db.flush()
    await db.refresh(vote)
    await _settle_rsvp_notification(db, voter_member.id, event_id)
    return vote


async def retract_vote(
    db: AsyncSession,
    *,
    event_id: uuid.UUID,
    voter_member: TenantMember,
) -> None:
    """Delete the voter's row on an open event. Idempotent: 404 if no row."""
    stmt = select(Event).where(Event.id == event_id)
    event = (await db.execute(stmt)).scalar_one_or_none()
    if not event or event.tenant_id != voter_member.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )
    if event.status != "open":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Voting closed"
        )

    vote_stmt = select(EventVote).where(
        EventVote.event_id == event_id,
        EventVote.voter_member_id == voter_member.id,
    )
    vote = (await db.execute(vote_stmt)).scalar_one_or_none()
    if not vote:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Vote not found"
        )
    await db.delete(vote)
    await db.flush()
