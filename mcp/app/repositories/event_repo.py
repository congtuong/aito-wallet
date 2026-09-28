"""Event repository — direct DB ops for MCP tools."""
from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.event import Event, EventVote
from app.models.tenant_member import TenantMember
from app.utils.datetime_utils import parse_iso_datetime


class EventRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, event_id: uuid.UUID) -> Event | None:
        return await self.session.get(Event, event_id)

    async def list_by_tenant(
        self,
        tenant_id: uuid.UUID,
        status_filter: str | None,
    ) -> tuple[list[Event], dict[uuid.UUID, int]]:
        stmt = select(Event).where(Event.tenant_id == tenant_id)
        if status_filter:
            stmt = stmt.where(Event.status == status_filter)
        events = list((await self.session.execute(stmt)).scalars().all())
        ids = [e.id for e in events]
        counts: dict[uuid.UUID, int] = {}
        if ids:
            vote_rows = (
                await self.session.execute(
                    select(EventVote.event_id, func.count(EventVote.id))
                    .where(EventVote.event_id.in_(ids))
                    .group_by(EventVote.event_id)
                )
            ).all()
            for eid, n in vote_rows:
                counts[eid] = int(n)
        return events, counts

    async def create(
        self,
        *,
        tenant_id: uuid.UUID,
        created_by_member_id: uuid.UUID,
        title: str,
        description: str | None,
        start_time: str | None,
        end_time: str | None,
        location: str | None,
    ) -> Event:
        event = Event(
            tenant_id=tenant_id,
            created_by_member_id=created_by_member_id,
            title=title.strip(),
            description=description,
            start_time=parse_iso_datetime(start_time),
            end_time=parse_iso_datetime(end_time),
            location=location,
            status="open",
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def set_status(
        self,
        event: Event,
        status: str,
    ) -> Event:
        event.status = status
        if status == "voting_closed":
            from datetime import datetime, timezone

            event.voting_closed_at = datetime.now(timezone.utc)
        await self.session.flush()
        return event

    async def cast_vote(
        self,
        *,
        event: Event,
        voter: TenantMember,
        kind: str,
    ) -> EventVote | None:
        # Idempotent: only create if not already present
        existing = (
            await self.session.execute(
                select(EventVote).where(
                    EventVote.event_id == event.id,
                    EventVote.voter_member_id == voter.id,
                )
            )
        ).scalar_one_or_none()
        if existing:
            return existing
        vote = EventVote(
            event_id=event.id,
            voter_member_id=voter.id,
            voter_kind=kind,
            voter_name_snapshot=voter.name,
            voter_user_id=voter.user_id,
        )
        self.session.add(vote)
        try:
            await self.session.flush()
        except IntegrityError:
            return None
        return vote

    async def list_voters(self, event_id: uuid.UUID) -> list[uuid.UUID]:
        rows = (
            await self.session.execute(
                select(EventVote.voter_member_id).where(
                    EventVote.event_id == event_id
                )
            )
        ).all()
        return [r[0] for r in rows]

    async def vote_counts_per_event(
        self,
        event_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, int]:
        if not event_ids:
            return {}
        rows = (
            await self.session.execute(
                select(EventVote.event_id, EventVote.voter_member_id).where(
                    EventVote.event_id.in_(event_ids)
                )
            )
        ).all()
        counts: dict[uuid.UUID, int] = defaultdict(int)
        for eid, _mid in rows:
            counts[eid] += 1
        return dict(counts)
