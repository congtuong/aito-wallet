"""Event lifecycle service.

Manages event CRUD, host authorization, and vote count lookups.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from courtpay.models.event import Event, EventVote
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.event import (
    EventCreate,
    EventDetailResponse,
    EventListResponse,
    EventMemberRosterItem,
    EventMemberRosterResponse,
    EventUpdate,
    EventVoteResponse,
)
from courtpay.services.notifications.actions import (
    NotificationAction,
    NotificationMetadata,
)
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.time import now_utc

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _format_event_when(value: datetime | None) -> str:
    """Render an event start time as `HH:MM DD/MM` in VN time, '' when unset."""
    if value is None:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(_VN_TZ).strftime("%H:%M %d/%m")


def _event_created_message(event: Event, creator_name: str) -> str:
    """Body copy for the 'new event' notification."""
    when = _format_event_when(event.start_time)
    at = f" vào {when}" if when else ""
    where = f" tại {event.location.strip()}" if (event.location or "").strip() else ""
    return (
        f'{creator_name} vừa tạo sự kiện "{event.title}"{at}{where}. '
        "Bấm để xem và điểm danh."
    )


def _event_reminder_message(event: Event, actor_name: str) -> str:
    """Body copy for a re-sent 'event reminder' notification."""
    when = _format_event_when(event.start_time)
    at = f" vào {when}" if when else ""
    where = f" tại {event.location.strip()}" if (event.location or "").strip() else ""
    return (
        f'{actor_name} nhắc bạn về sự kiện "{event.title}"{at}{where}. '
        "Bấm để xem và điểm danh."
    )


def _rsvp_actions(tenant_id: uuid.UUID, event_id: uuid.UUID) -> dict:
    """One-tap RSVP buttons for a member who has an account.

    The URLs are the ordinary authenticated vote endpoints, so the in-app
    renderer calls them with the reader's own session. A ghost (no account)
    cannot call them, so it gets the link only — never a button that would
    403.
    """
    base = f"/api/tenants/{tenant_id}/events/{event_id}"
    return NotificationMetadata(
        [
            NotificationAction(
                id="join",
                label="Tham gia",
                url=f"{base}/vote",
                method="POST",
                variant="primary",
                payload={"vote_kind": "yes"},
            ),
            NotificationAction(
                id="decline",
                label="Không tham gia",
                url=f"{base}/vote",
                method="POST",
                variant="outline",
                payload={"vote_kind": "no"},
            ),
        ]
    ).to_dict()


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


def _ensure_staff(member: TenantMember) -> None:
    """Answering *for* another member is staff-only, host or not.

    Managing your own event (edit/close) is a host power; deciding what
    someone else answered is not, so the creator role does not qualify here.
    """
    if member.role not in {"owner", "admin", "tenant_admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an owner or admin can record an RSVP for a member",
        )


def _validate_time_range(start: datetime | None, end: datetime | None) -> None:
    """Reject events where end_time is set but precedes start_time."""
    if start is not None and end is not None and end < start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_time must be on or after start_time",
        )


def _resolve_new_time_range(
    event: Event, payload: EventUpdate
) -> tuple[datetime | None, datetime | None]:
    """Resolve the effective start/end times after applying an update payload."""
    new_start = (
        payload.start_time if payload.start_time is not None else event.start_time
    )
    new_end = payload.end_time if payload.end_time is not None else event.end_time
    return new_start, new_end


def _has_yes_vote(votes: list[EventVote], member_id: uuid.UUID) -> bool:
    """Return True when the member has cast a 'yes' vote."""
    return any(v.voter_member_id == member_id and v.vote_kind == "yes" for v in votes)


def _roster_item(
    member: TenantMember, votes_by_member: dict[uuid.UUID, EventVote]
) -> EventMemberRosterItem:
    """Build one roster entry for a member, attaching their vote if any."""
    vote = votes_by_member.get(member.id)
    return EventMemberRosterItem(
        member_id=member.id,
        name=member.name,
        vote_kind=vote.vote_kind if vote is not None else None,
        voted_at=vote.voted_at if vote is not None else None,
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
        await self._notify_created(event, created_by_member)
        return event

    async def _notify_created(self, event: Event, creator: TenantMember) -> None:
        """Enqueue a 'new event' notification for every other active member.

        Runs inside the creation transaction: a single flush writes the event
        and its notification rows, so a failed commit leaves neither behind.
        """
        await self._notify_members(
            event,
            actor=creator,
            notification_type="event_created",
            title=f"Sự kiện mới: {event.title}",
            message=_event_created_message(event, creator.name),
        )

    async def notify_members(
        self, *, event_id: uuid.UUID, requester_member: TenantMember
    ) -> dict[str, int]:
        """Re-send an `event_reminder` to every active member but the caller.

        Host/admin only, mirroring update/delete. Returns the recipient count
        and the per-channel counts actually queued, so the caller can tell
        "no email" from "no recipient".
        """
        event = await self.get(event_id=event_id)
        if not event or event.tenant_id != requester_member.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
            )
        _ensure_host_or_admin(event, requester_member)
        if event.status in {"cancelled", "converted"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot notify members about a '{event.status}' event",
            )
        return await self._notify_members(
            event,
            actor=requester_member,
            notification_type="event_reminder",
            title=f"Nhắc lịch: {event.title}",
            message=_event_reminder_message(event, requester_member.name),
        )

    async def _notify_members(
        self,
        event: Event,
        *,
        actor: TenantMember,
        notification_type: str,
        title: str,
        message: str,
    ) -> dict[str, int]:
        """Enqueue one notification row per active member except ``actor``.

        Members with an account also carry the one-tap RSVP actions; ghosts
        get the deep link only, since the vote endpoints need an account.
        Returns ``{notified, in_app, telegram, email}`` counts: a channel is
        counted only when its delivery entry was written, i.e. the recipient
        enabled it and the transport can reach them.
        """
        members = await self._load_roster_members(event.tenant_id)
        recipients = [m for m in members if m.id != actor.id]
        counts = {"notified": 0, "in_app": 0, "telegram": 0, "email": 0}
        if not recipients:
            return counts

        outbox = NotificationOutbox(self.session)
        base_metadata = {
            "event_id": str(event.id),
            "event_status": event.status,
            "deep_link_share": f"/t/{event.tenant_id}/share/events/{event.id}",
        }
        # RSVP is only possible while voting is open: a closed event's
        # reminder must not carry buttons the vote route would reject.
        rsvp_actions = (
            _rsvp_actions(event.tenant_id, event.id) if event.status == "open" else {}
        )
        for member in recipients:
            metadata = dict(base_metadata)
            if member.user_id is not None:
                metadata.update(rsvp_actions)
            notification = await outbox.enqueue(
                tenant_id=event.tenant_id,
                member_id=member.id,
                type=notification_type,
                title=title,
                message=message,
                notif_metadata=metadata,
                channels=("in_app", "telegram", "email"),
            )
            counts["notified"] += 1
            for channel in notification.delivery_status:
                if channel in counts:
                    counts[channel] += 1
        return counts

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
            .order_by(Event.created_at.desc(), Event.id.desc())
        )
        if status_filter:
            stmt = stmt.where(Event.status == status_filter)

        events, total = await self.repo.get_paginated(
            stmt=stmt, page=page, page_size=page_size
        )

        event_ids = [e.id for e in events]
        vote_count_by_event = await self._fetch_vote_counts(event_ids)
        joined_by_event = await self._fetch_joined_flags(event_ids, viewer_member_id)

        return events, total, vote_count_by_event, joined_by_event

    async def _fetch_vote_counts(
        self, event_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, int]:
        """Count votes per event for the given event ids."""
        if not event_ids:
            return {}
        counts_stmt = (
            select(EventVote.event_id, func.count(EventVote.id))
            .where(EventVote.event_id.in_(event_ids))
            .group_by(EventVote.event_id)
        )
        count_rows = (await self.session.execute(counts_stmt)).all()
        return {row[0]: int(row[1]) for row in count_rows}

    async def _fetch_joined_flags(
        self, event_ids: list[uuid.UUID], viewer_member_id: uuid.UUID | None
    ) -> dict[uuid.UUID, bool]:
        """Map event id -> whether the viewer joined (voted yes) on that event."""
        if not event_ids or viewer_member_id is None:
            return {}
        joined_stmt = select(EventVote.event_id).where(
            EventVote.event_id.in_(event_ids),
            EventVote.voter_member_id == viewer_member_id,
            EventVote.vote_kind == "yes",
        )
        joined_event_ids = {
            row[0] for row in (await self.session.execute(joined_stmt)).all()
        }
        return {eid: (eid in joined_event_ids) for eid in event_ids}

    async def get(self, *, event_id: uuid.UUID) -> Event | None:
        stmt = (
            select(Event).where(Event.id == event_id).options(selectinload(Event.votes))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def _get_creator_name(self, creator_member_id: uuid.UUID) -> str:
        """Return the display name of the event creator, or 'Unknown'."""
        creator_stmt = select(TenantMember.name).where(
            TenantMember.id == creator_member_id
        )
        created_by_name = (
            await self.session.execute(creator_stmt)
        ).scalar_one_or_none() or "Unknown"
        return created_by_name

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

        created_by_name = await self._get_creator_name(event.created_by_member_id)

        votes = [EventVoteResponse.model_validate(v) for v in event.votes]
        is_joined = _has_yes_vote(event.votes, member.id)

        return EventDetailResponse(
            id=event.id,
            title=event.title,
            start_time=event.start_time,
            end_time=event.end_time,
            location=event.location,
            status=event.status,
            vote_count=len(event.votes),
            is_joined=is_joined,
            created_by_member_id=event.created_by_member_id,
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
            created_by_member_id=event.created_by_member_id,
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
        new_start, new_end = _resolve_new_time_range(event, payload)
        _validate_time_range(new_start, new_end)

        self._apply_event_update(event, payload)

        await self.session.flush()
        await self.session.refresh(event)
        return event

    def _apply_event_update(self, event: Event, payload: EventUpdate) -> None:
        """Copy the explicitly-set fields of the payload onto the event."""
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(event, key, value)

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
        event.voting_closed_at = now_utc()
        await self.session.flush()
        await self.session.refresh(event)
        return event

    async def record_vote_for_member(
        self,
        *,
        event_id: uuid.UUID,
        requester_member: TenantMember,
        member_id: uuid.UUID,
        vote_kind: str,
    ) -> EventVote:
        """Staff records an RSVP for a member who has not answered.

        Only fills a gap: a member's own answer is never overwritten here, and
        the roster is frozen once voting closes. The unique
        ``(event_id, voter_member_id)`` index makes the "not answered" check
        safe against two staff members acting at once.
        """
        event = await self.get(event_id=event_id)
        if not event or event.tenant_id != requester_member.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
            )
        # The host may run the event, but only staff answer on someone's behalf.
        _ensure_staff(requester_member)
        if event.status != "open":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Voting is closed"
            )

        target = await self.session.get(TenantMember, member_id)
        if (
            target is None
            or target.tenant_id != event.tenant_id
            or target.archived_at is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
            )

        existing = (
            await self.session.execute(
                select(EventVote).where(
                    EventVote.event_id == event.id,
                    EventVote.voter_member_id == target.id,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Member already responded",
            )

        vote = EventVote(
            event_id=event.id,
            voter_member_id=target.id,
            voter_name_snapshot=target.name,
            voter_user_id=target.user_id,
            vote_kind=vote_kind,
            voted_at=now_utc(),
        )
        self.session.add(vote)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            # Lost the race with another host (or the member's own vote).
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Member already responded",
            ) from exc
        await self.session.refresh(vote)
        return vote

    async def remove_vote_for_member(
        self,
        *,
        event_id: uuid.UUID,
        requester_member: TenantMember,
        member_id: uuid.UUID,
    ) -> None:
        """Staff takes a member's answer back off an open event.

        Mirrors ``record_vote_for_member``: owner/admin only. Deleting the row
        puts the member back in the "no response" bucket, so a mistaken or
        changed RSVP can be corrected before voting closes, which also keeps
        that member out of the conversion's voter pool. The roster is frozen
        once voting closes, like every other vote write.
        """
        event = await self.get(event_id=event_id)
        if not event or event.tenant_id != requester_member.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
            )
        _ensure_staff(requester_member)
        if event.status != "open":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Voting is closed"
            )

        vote = next((v for v in event.votes if v.voter_member_id == member_id), None)
        if vote is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Vote not found"
            )
        # Drop it through the relationship so the loaded collection stays
        # correct in this session; delete-orphan removes the row at flush.
        event.votes.remove(vote)
        await self.session.flush()

    async def list_member_roster(
        self,
        *,
        event_id: uuid.UUID,
        requester_member: TenantMember,
    ) -> EventMemberRosterResponse:
        """Build a per-member RSVP roster for one event.

        Returns every active tenant member plus their vote on this event
        (or null vote_kind for non-responders). Only accounts that can
        actually be billed show up here.
        """
        event = await self.get(event_id=event_id)
        if not event or event.tenant_id != requester_member.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
            )

        members = await self._load_roster_members(requester_member.tenant_id)
        votes_by_member = await self._load_votes_by_member(event_id)

        items = [_roster_item(m, votes_by_member) for m in members]
        return EventMemberRosterResponse(event_id=event.id, members=items)

    async def _load_roster_members(self, tenant_id: uuid.UUID) -> list[TenantMember]:
        """Load the active (non-archived) tenant members, name-ordered."""
        members_result = await self.session.execute(
            select(TenantMember)
            .where(
                TenantMember.tenant_id == tenant_id,
                TenantMember.archived_at.is_(None),
            )
            .order_by(TenantMember.name.asc())
        )
        return list(members_result.scalars().all())

    async def _load_votes_by_member(
        self, event_id: uuid.UUID
    ) -> dict[uuid.UUID, EventVote]:
        """Map voter member id -> vote for the given event."""
        votes_result = await self.session.execute(
            select(EventVote).where(EventVote.event_id == event_id)
        )
        return {
            v.voter_member_id: v
            for v in votes_result.scalars().all()
            if v.voter_member_id is not None
        }
