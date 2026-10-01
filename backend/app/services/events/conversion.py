"""Convert a closed event into a shared CashOut."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.event import Event
from app.models.tenant_member import TenantMember
from app.schemas.event import (
    EventConvertRequest,
    EventDetailResponse,
    EventVoteResponse,
)
from app.services.cash_outs.service import CashOutService
from app.services.notifications.factory import build_default_notification_channels
from app.services.notifications.service import NotificationService
from app.tasks.queue import TaskQueue


async def _build_event_detail(
    db: AsyncSession, event: Event, viewer_member_id: uuid.UUID
) -> EventDetailResponse:
    creator_stmt = select(TenantMember.name).where(
        TenantMember.id == event.created_by_member_id
    )
    created_by_name = (await db.execute(creator_stmt)).scalar_one_or_none() or "Unknown"
    votes = [EventVoteResponse.model_validate(v) for v in event.votes]
    is_joined = any(
        v.voter_member_id == viewer_member_id and v.vote_kind == "yes"
        for v in event.votes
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


async def convert_to_cash_out(
    db: AsyncSession,
    *,
    event_id: uuid.UUID,
    requester_member: TenantMember,
    payload: EventConvertRequest,
    queue: TaskQueue | None = None,
) -> tuple[EventDetailResponse, uuid.UUID]:
    """Convert a voting-closed event into a CashOut.

    Returns (event detail, cash_out_id).
    """
    stmt = select(Event).where(Event.id == event_id).options(selectinload(Event.votes))
    event = (await db.execute(stmt)).scalar_one_or_none()
    if not event or event.tenant_id != requester_member.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )
    if (
        event.created_by_member_id != requester_member.id
        and requester_member.role not in {"owner", "admin", "tenant_admin"}
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the host or admin can convert this event",
        )
    if event.status != "voting_closed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Event status must be 'voting_closed' (got '{event.status}')",
        )

    voter_ids = sorted({v.voter_member_id for v in event.votes})
    if payload.split_type != "host_pays_all" and not voter_ids:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No voters found — cannot convert with non-host split",
        )

    # Validate paid_by_member_id is a tenant member
    paid_by_stmt = select(TenantMember.id).where(
        TenantMember.id == payload.paid_by_member_id,
        TenantMember.tenant_id == event.tenant_id,
    )
    if (await db.execute(paid_by_stmt)).scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="paid_by_member_id is not a member of this tenant",
        )

    # Validate split math
    if payload.split_type == "custom":
        if not payload.custom_amounts:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="custom_amounts required for custom split",
            )
        voter_keys = {str(v) for v in voter_ids}
        provided_keys = set(payload.custom_amounts.keys())
        if provided_keys != voter_keys:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="custom_amounts keys must match voter member IDs exactly",
            )
        total = sum(payload.custom_amounts.values())
        if total != payload.total_amount:
            diff = payload.total_amount - total
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"Custom split sum ({total}) does not match total_amount "
                    f"({payload.total_amount}); diff={diff}"
                ),
            )
    elif payload.split_type == "percentage":
        if not payload.percentages:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="percentages required for percentage split",
            )
        voter_keys = {str(v) for v in voter_ids}
        provided_keys = set(payload.percentages.keys())
        if provided_keys != voter_keys:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="percentages keys must match voter member IDs exactly",
            )
        total_pct = sum(payload.percentages.values())
        if total_pct != 100:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Percentages must sum to 100 (got {total_pct})",
            )

    # Resolve voter members (handle host_pays_all which has no voters)
    if payload.split_type == "host_pays_all":
        participant_ids = [payload.paid_by_member_id]
        line_split_type: Literal["equal", "custom", "percentage"] = "equal"
        custom_amounts: dict[str, int] | None = None
        percentages: dict[str, int] | None = None
    else:
        participant_ids = voter_ids
        line_split_type = payload.split_type  # equal | custom | percentage
        custom_amounts = (
            payload.custom_amounts if payload.split_type == "custom" else None
        )
        percentages = (
            payload.percentages if payload.split_type == "percentage" else None
        )

    line_items_data: list[dict] = [
        {
            "description": payload.line_item_description,
            "quantity": 1,
            "unit_price": payload.total_amount,
            "discount_amount": 0,
            "split_type": line_split_type,
            "participant_ids": participant_ids,
            "custom_amounts": custom_amounts,
            "percentages": percentages,
        }
    ]

    cash_out_service = CashOutService(db)
    cash_out = await cash_out_service.create(
        tenant_id=event.tenant_id,
        created_by=requester_member.id,
        paid_by=payload.paid_by_member_id,
        title=payload.title or event.title,
        category=payload.category,
        line_items_data=line_items_data,
        notes=payload.notes,
    )

    event.cash_out_id = cash_out.id
    event.host_paid_by_member_id = payload.paid_by_member_id
    event.status = "converted"
    event.converted_at = datetime.now(timezone.utc)
    await db.flush()
    await db.refresh(event)

    # Re-fetch with votes eager-loaded
    event_stmt = (
        select(Event).where(Event.id == event_id).options(selectinload(Event.votes))
    )
    event = (await db.execute(event_stmt)).scalar_one()

    detail = await _build_event_detail(db, event, requester_member.id)

    # Dispatch notifications (best-effort, do not block conversion)
    try:
        notif_service = NotificationService(
            build_default_notification_channels(db, queue)
        )
        deep_link = f"/t/{event.tenant_id}/finance?cashOut={cash_out.id}"
        notified: set[uuid.UUID] = set()
        voter_member_ids = {v.voter_member_id for v in event.votes}
        voter_member_ids.add(payload.paid_by_member_id)
        for member_id in voter_member_ids:
            if member_id in notified:
                continue
            notified.add(member_id)
            await notif_service.create(
                tenant_id=event.tenant_id,
                member_id=member_id,
                type="event_converted",
                title=f"Event '{event.title}' converted",
                message=(
                    f"The event '{event.title}' has been converted to a shared "
                    f"expense. Tap to view."
                ),
                notif_metadata={"deep_link": deep_link},
            )
    except Exception:
        # Notifications are best-effort; conversion has already been persisted
        pass

    return detail, cash_out.id
