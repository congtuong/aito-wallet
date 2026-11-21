"""Authenticated event endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.event import (
    EventConvertRequest,
    EventConvertResponse,
    EventCreate,
    EventDetailResponse,
    EventMemberRosterResponse,
    EventMemberVoteRequest,
    EventNotifyResponse,
    EventUpdate,
    EventVoteRequest,
    EventVoteResponse,
)
from courtpay.schemas.pagination import PaginatedData, PaginatedResponse
from courtpay.services.events import conversion, votes
from courtpay.services.events.service import EventService
from courtpay.shared.dependencies import get_tenant_member
from courtpay.tasks.queue import ArqQueue
from courtpay.dependencies import get_verified_tenant_member


router = APIRouter(prefix="/api/tenants/{tenant_id}/events", tags=["events"])


@router.post(
    "", response_model=EventDetailResponse, status_code=status.HTTP_201_CREATED
)
async def create_event(
    tenant_id: uuid.UUID,
    data: EventCreate,
    member: Annotated[TenantMember, Depends(get_verified_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> EventDetailResponse:
    service = EventService(db)
    event = await service.create(
        tenant_id=tenant_id,
        created_by_member=member,
        payload=data,
    )
    return await service.get_for_member(event_id=event.id, member=member)


@router.get("", response_model=PaginatedResponse[dict])
async def list_events(
    tenant_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=500),
) -> PaginatedResponse[dict]:
    service = EventService(db)
    events, total, vote_counts, joined_map = await service.list(
        tenant_id=tenant_id,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
        viewer_member_id=member.id,
    )

    from sqlalchemy import select

    from courtpay.models.tenant_member import TenantMember as TM

    creator_ids = {e.created_by_member_id for e in events}
    name_map: dict[uuid.UUID, str] = {}
    if creator_ids:
        name_stmt = select(TM.id, TM.name).where(TM.id.in_(creator_ids))
        rows = (await db.execute(name_stmt)).all()
        name_map = {row[0]: row[1] for row in rows}

    items = [
        (
            await service.to_list_response(
                e,
                vote_count=vote_counts.get(e.id, 0),
                is_joined=joined_map.get(e.id, False),
                created_by_name=name_map.get(e.created_by_member_id, "Unknown"),
            )
        ).model_dump(mode="json")
        for e in events
    ]
    return PaginatedData.create(
        items=items, total=total, page=page, page_size=page_size
    )


@router.get("/{event_id}", response_model=EventDetailResponse)
async def get_event(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> EventDetailResponse:
    service = EventService(db)
    return await service.get_for_member(event_id=event_id, member=member)


@router.patch("/{event_id}", response_model=EventDetailResponse)
async def update_event(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    data: EventUpdate,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> EventDetailResponse:
    service = EventService(db)
    await service.update(event_id=event_id, requester_member=member, payload=data)
    return await service.get_for_member(event_id=event_id, member=member)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> None:
    service = EventService(db)
    await service.delete(event_id=event_id, requester_member=member)


@router.post("/{event_id}/close-voting", response_model=EventDetailResponse)
async def close_voting(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> EventDetailResponse:
    service = EventService(db)
    await service.close_voting(event_id=event_id, requester_member=member)
    return await service.get_for_member(event_id=event_id, member=member)


@router.post("/{event_id}/notify", response_model=EventNotifyResponse)
async def notify_event_members(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> EventNotifyResponse:
    """Re-send a reminder about this event to the rest of the tenant.

    Host/admin only. Creating an event already notifies members once; this
    is the explicit nudge for people who have not RSVP'd yet.
    """
    service = EventService(db)
    summary = await service.notify_members(event_id=event_id, requester_member=member)
    return EventNotifyResponse(**summary)


@router.post(
    "/{event_id}/vote",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
)
async def cast_vote(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    payload: EventVoteRequest = EventVoteRequest(),
    member: Annotated[TenantMember, Depends(get_verified_tenant_member)] = ...,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")] = ...,
    notification_id: uuid.UUID | None = None,
) -> dict:
    vote = await votes.cast_vote(
        db,
        event_id=event_id,
        voter_member=member,
        vote_kind=payload.vote_kind,
        notification_id=notification_id,
    )
    return EventVoteResponse.model_validate(vote).model_dump(mode="json")


@router.post(
    "/{event_id}/votes",
    response_model=EventVoteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def record_member_vote(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    data: EventMemberVoteRequest,
    member: Annotated[TenantMember, Depends(get_verified_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> EventVoteResponse:
    """Staff (owner/admin) records an RSVP for a member who has not answered.

    Creating an event does not grant this: a plain member who hosts it still
    cannot answer on someone's behalf. A member's own answer is never
    overwritten (409) and the roster is frozen once voting closes.
    """
    service = EventService(db)
    vote = await service.record_vote_for_member(
        event_id=event_id,
        requester_member=member,
        member_id=data.member_id,
        vote_kind=data.vote_kind,
    )
    return EventVoteResponse.model_validate(vote)


@router.delete("/{event_id}/votes/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member_vote(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    member_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_verified_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> None:
    """Staff (owner/admin) takes a member's RSVP back off the event.

    Same authority as recording one: a plain member who hosts the event still
    cannot edit someone else's answer. Refused once voting closes, which keeps
    the conversion's voter pool stable.
    """
    service = EventService(db)
    await service.remove_vote_for_member(
        event_id=event_id,
        requester_member=member,
        member_id=member_id,
    )


@router.delete("/{event_id}/vote", status_code=status.HTTP_204_NO_CONTENT)
async def retract_vote(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> None:
    await votes.retract_vote(db, event_id=event_id, voter_member=member)


@router.get(
    "/{event_id}/members",
    response_model=EventMemberRosterResponse,
)
async def list_event_members(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> EventMemberRosterResponse:
    """Per-member RSVP roster for one event.

    Returns every active tenant member with their vote on the event
    (or null vote_kind / voted_at for non-responders). Used by the
    detail modal to render the Going / Declined / No-response buckets.
    """
    service = EventService(db)
    return await service.list_member_roster(event_id=event_id, requester_member=member)


@router.post("/{event_id}/convert", response_model=EventConvertResponse)
async def convert_event(
    tenant_id: uuid.UUID,
    event_id: uuid.UUID,
    data: EventConvertRequest,
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> EventConvertResponse:
    detail, cash_out_id = await conversion.convert_to_cash_out(
        db,
        event_id=event_id,
        requester_member=member,
        payload=data,
        queue=ArqQueue(),
    )
    return EventConvertResponse(event=detail, cash_out_id=cash_out_id)
