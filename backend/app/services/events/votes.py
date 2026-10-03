"""Vote casting / retraction logic for events."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event, EventVote
from app.models.tenant_member import TenantMember


async def cast_vote(
    db: AsyncSession,
    *,
    event_id: uuid.UUID,
    voter_member: TenantMember,
    vote_kind: Literal["yes", "no"] = "yes",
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

    existing_stmt = select(EventVote).where(
        EventVote.event_id == event_id,
        EventVote.voter_member_id == voter_member.id,
    )
    existing = (await db.execute(existing_stmt)).scalar_one_or_none()
    if existing:
        existing.vote_kind = vote_kind
        existing.voted_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(existing)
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
