"""Ghost-member event endpoints (vote on public events via PIN-authed JWT).

Auth = share_token (query param) + ghost JWT (Authorization header). share_token
is the tenant-level gate so a single rotation invalidates all ghost surfaces
in lockstep with the iCal feed. Tenant identity is derived from the JWT member.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.middleware.ghost_rate_limit import check_vote
from app.models.event import Event, EventVote
from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.schemas.event import EventPublicView, EventVoteResponse
from app.services.events import votes
from app.shared.dependencies import get_tenant_member_from_token


router = APIRouter(prefix="/api/ghost/events", tags=["ghost-events"])


def _client_ip(request: Request) -> str:
    """Honor X-Forwarded-For first (behind nginx/Caddy); fall back to the
    socket peer for direct exposure. Mirrors routers/ghost.py."""
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def _load_event_for_ghost(
    db: AsyncSession, event_id: uuid.UUID, member: TenantMember
) -> Event:
    stmt = select(Event).where(Event.id == event_id).options(selectinload(Event.votes))
    event = (await db.execute(stmt)).scalar_one_or_none()
    if not event or event.tenant_id != member.tenant_id:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


async def _assert_share_token(
    db: AsyncSession,
    member: TenantMember,
    share_token: uuid.UUID,
) -> None:
    """Verify the share_token matches the member's tenant (rotation gate)."""
    tenant = (
        await db.execute(
            select(Tenant).where(
                Tenant.id == member.tenant_id,
                Tenant.share_token == share_token,
            )
        )
    ).scalar_one_or_none()
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing share token",
        )


@router.get("/{event_id}", response_model=EventPublicView)
async def get_event_for_ghost(
    event_id: uuid.UUID,
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
    member: Annotated[TenantMember, Depends(get_tenant_member_from_token)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EventPublicView:
    await _assert_share_token(db, member, share_token)
    event = await _load_event_for_ghost(db, event_id, member)
    my_vote: EventVote | None = None
    for v in event.votes:
        if v.voter_member_id == member.id:
            my_vote = v
            break
    return EventPublicView(
        id=event.id,
        title=event.title,
        description=event.description,
        start_time=event.start_time,
        end_time=event.end_time,
        location=event.location,
        status=event.status,
        vote_count=len(event.votes),
        my_vote=(EventVoteResponse.model_validate(my_vote) if my_vote else None),
    )


@router.post(
    "/{event_id}/vote",
    response_model=EventVoteResponse,
    status_code=status.HTTP_201_CREATED,
)
async def cast_ghost_vote(
    event_id: uuid.UUID,
    request: Request,
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
    member: Annotated[TenantMember, Depends(get_tenant_member_from_token)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EventVoteResponse:
    if not check_vote(_client_ip(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many vote attempts. Try again later.",
        )
    await _assert_share_token(db, member, share_token)
    vote = await votes.cast_vote(
        db, event_id=event_id, voter_member=member, kind="ghost"
    )
    return EventVoteResponse.model_validate(vote)


@router.delete("/{event_id}/vote", status_code=status.HTTP_204_NO_CONTENT)
async def retract_ghost_vote(
    event_id: uuid.UUID,
    request: Request,
    share_token: Annotated[uuid.UUID, Query(description="Per-tenant share token UUID")],
    member: Annotated[TenantMember, Depends(get_tenant_member_from_token)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    if not check_vote(_client_ip(request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many vote attempts. Try again later.",
        )
    await _assert_share_token(db, member, share_token)
    await votes.retract_vote(db, event_id=event_id, voter_member=member)
