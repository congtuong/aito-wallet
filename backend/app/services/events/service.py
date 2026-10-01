"""Event lifecycle service.

Manages event CRUD, host authorization, and vote count lookups.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.event import Event, EventVote
from app.models.tenant_member import TenantMember
from app.schemas.event import (
    EventCreate,
    EventDetailResponse,
    EventListResponse,
    EventMemberRosterItem,
    EventMemberRosterResponse,
    EventUpdate,
    EventVoteResponse,
)
from app.shared.repository import SQLAlchemyRepository


def _ensure_host_or_admin(event: Event, member: TenantMember) -> None:
    if event.created_by_member_id != member.id and member.role not in {
        "owner",
        "admin",
        "tenant_admin",
    }:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the host or an admin can perform this action",
        )


def _validate_time_range(start: datetime | None, end: datetime | None) -> None:
    """Reject events where end_time is set but precedes start_time."""
    if start is not None and end is not None and end < start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_time must be on or after start_time",
        )


class EventService:
    """Service for event CRUD + authorization."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = SQLAlchemyRepository(Event, session)

    async def create(
        self,
        *,
        tenant_id: uuid.UUID,
        created_by_member: TenantMember,
        payload: EventCreate,
    ) -> Event:
        _validate_time_range(payload.start_time, payload.end_time)
        event = Event(
            tenant_id=tenant_id,
            title=payload.title.strip(),
            description=payload.description,
            start_time=payload.start_time,
            end_time=payload.end_time,
            location=payload.location,
            created_by_member_id=created_by_member.id,
            status="open",
        )
        self.session.add(event)
        await self.session.flush()
        await self.session.refresh(event)
        return event

    async def list(
        self,
        *,
        tenant_id: uuid.UUID,
        status_filter: str | None,
        page: int,
        page_size: int,
        viewer_member_id: uuid.UUID | None = None,
    ) -> tuple[list[Event], int, dict[uuid.UUID, int], dict[uuid.UUID, bool]]:
        """Return (events, total, vote_count_by_event, joined_by_event)."""
        stmt = (
            select(Event)
            .where(Event.tenant_id == tenant_id)
            .order_by(Event.created_at.desc())
        )
        if status_filter:
            stmt = stmt.where(Event.status == status_filter)

        events, total = await self.repo.get_paginated(
            stmt=stmt, page=page, page_size=page_size
        )

        event_ids = [e.id for e in events]
        vote_count_by_event: dict[uuid.UUID, int] = {}
        joined_by_event: dict[uuid.UUID, bool] = {}
        if event_ids:
            counts_stmt = (
                select(EventVote.event_id, func.count(EventVote.id))
                .where(EventVote.event_id.in_(event_ids))
                .group_by(EventVote.event_id)
            )
            count_rows = (await self.session.execute(counts_stmt)).all()
            vote_count_by_event = {row[0]: int(row[1]) for row in count_rows}

            if viewer_member_id is not None:
                joined_stmt = select(EventVote.event_id).where(
                    EventVote.event_id.in_(event_ids),
                    EventVote.voter_member_id == viewer_member_id,
                )
                joined_event_ids = {
                    row[0] for row in (await self.session.execute(joined_stmt)).all()
                }
                joined_by_event = {eid: (eid in joined_event_ids) for eid in event_ids}

        return events, total, vote_count_by_event, joined_by_event

    async def get(self, *, event_id: uuid.UUID) -> Event | None:
        stmt = (
            select(Event).where(Event.id == event_id).options(selectinload(Event.votes))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_for_member(
        self,
        *,
        event_id: uuid.UUID,
        member: TenantMember,
    ) -> EventDetailResponse:
        event = await self.get(event_id=event_id)
        if not event or event.tenant_id != member.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
            )

        creator_stmt = select(TenantMember.name).where(
            TenantMember.id == event.created_by_member_id
        )
        created_by_name = (
            await self.session.execute(creator_stmt)
        ).scalar_one_or_none() or "Unknown"

        votes = [EventVoteResponse.model_validate(v) for v in event.votes]
        is_joined = any(
            v.voter_member_id == member.id and v.vote_kind == "yes" for v in event.votes
        )

        return EventDetailResponse(
            id=event.id,
            title=event.title,
            start_time=event.start_time,
            end_time=event.end_time,
            location=event.location,
            status=event.status,
            vote_count=len(event.votes),
            is_joined=is_joined,
            created_by_name=created_by_name,
            created_at=event.created_at,
            description=event.description,
            voting_closed_at=event.voting_closed_at,
            converted_at=event.converted_at,
            cash_out_id=event.cash_out_id,
            host_paid_by_member_id=event.host_paid_by_member_id,
            votes=votes,
        )

    async def to_list_response(
        self,
        event: Event,
        *,
        vote_count: int,
        is_joined: bool,
        created_by_name: str,
    ) -> EventListResponse:
        return EventListResponse(
            id=event.id,
            title=event.title,
            start_time=event.start_time,
            end_time=event.end_time,
            location=event.location,
            status=event.status,
            vote_count=vote_count,
            is_joined=is_joined,
            created_by_name=created_by_name,
            created_at=event.created_at,
        )

    async def update(
        self,
        *,
        event_id: uuid.UUID,
        requester_member: TenantMember,
        payload: EventUpdate,
    ) -> Event:
        event = await self.get(event_id=event_id)
        if not event or event.tenant_id != requester_member.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
            )
        _ensure_host_or_admin(event, requester_member)
        if event.status not in {"open", "voting_closed"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot update event with status '{event.status}'",
            )

        # Validate time range when either field is being updated
        new_start = (
            payload.start_time if payload.start_time is not None else event.start_time
        )
        new_end = payload.end_time if payload.end_time is not None else event.end_time
        _validate_time_range(new_start, new_end)

        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(event, key, value)

        await self.session.flush()
        await self.session.refresh(event)
        return event

    async def delete(
        self,
        *,
        event_id: uuid.UUID,
        requester_member: TenantMember,
    ) -> None:
        event = await self.get(event_id=event_id)
        if not event or event.tenant_id != requester_member.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
            )
        _ensure_host_or_admin(event, requester_member)
        if event.status == "converted":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete converted event",
            )
        await self.session.delete(event)
        await self.session.flush()

    async def close_voting(
        self,
        *,
        event_id: uuid.UUID,
        requester_member: TenantMember,
    ) -> Event:
        event = await self.get(event_id=event_id)
        if not event or event.tenant_id != requester_member.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
            )
        _ensure_host_or_admin(event, requester_member)
        if event.status != "open":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Voting is not open",
            )
        event.status = "voting_closed"
        event.voting_closed_at = datetime.now(timezone.utc)
        await self.session.flush()
        await self.session.refresh(event)
        return event

    async def list_member_roster(
        self,
        *,
        event_id: uuid.UUID,
        requester_member: TenantMember,
    ) -> EventMemberRosterResponse:
        """Build a per-member RSVP roster for one event.

        Returns every active tenant member plus their vote on this event
        (or null vote_kind for non-responders). Ghost members that haven't
        registered as tenant members won't appear — only accounts that can
        actually be billed show up here.
        """
        event = await self.get(event_id=event_id)
        if not event or event.tenant_id != requester_member.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
            )

        members_result = await self.session.execute(
            select(TenantMember)
            .where(
                TenantMember.tenant_id == requester_member.tenant_id,
                TenantMember.archived_at.is_(None),
            )
            .order_by(TenantMember.name.asc())
        )
        members = list(members_result.scalars().all())

        votes_result = await self.session.execute(
            select(EventVote).where(EventVote.event_id == event_id)
        )
        votes_by_member = {
            v.voter_member_id: v
            for v in votes_result.scalars().all()
            if v.voter_member_id is not None
        }

        items = [
            EventMemberRosterItem(
                member_id=m.id,
                name=m.name,
                is_ghost=m.user_id is None,
                vote_kind=votes_by_member[m.id].vote_kind
                if m.id in votes_by_member
                else None,
                voted_at=votes_by_member[m.id].voted_at
                if m.id in votes_by_member
                else None,
            )
            for m in members
        ]
        return EventMemberRosterResponse(event_id=event.id, members=items)
