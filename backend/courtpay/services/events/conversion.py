"""Convert a closed event into a shared CashOut."""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from courtpay.models.event import Event
from courtpay.models.tenant_member import TenantMember
from courtpay.schemas.event import (
    EventConvertRequest,
    EventDetailResponse,
    EventVoteResponse,
)
from courtpay.services.cash_outs.port import new_cash_out_service
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.shared.roles import is_staff
from courtpay.shared.time import now_utc
from courtpay.tasks.queue import TaskQueue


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


async def _load_convertible_event(
    db: AsyncSession, event_id: uuid.UUID, requester_member: TenantMember
) -> Event:
    """Load the event and assert it exists and may be converted by the requester.

    The row is locked for the rest of the transaction: two hosts converting
    the same event at once would otherwise each create an expense and only
    one link would survive. The second caller waits here, then sees the
    converted status and is refused.
    """
    stmt = (
        select(Event)
        .where(Event.id == event_id)
        .options(selectinload(Event.votes))
        .with_for_update()
    )
    event = (await db.execute(stmt)).scalar_one_or_none()
    if not event or event.tenant_id != requester_member.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )
    _ensure_may_convert(event, requester_member)
    if event.status != "voting_closed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Event status must be 'voting_closed' (got '{event.status}')",
        )
    return event


def _ensure_may_convert(event: Event, requester_member: TenantMember) -> None:
    """Reject conversion requests from members who do not host the event."""
    if event.created_by_member_id != requester_member.id and not is_staff(
        requester_member.role
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the host or admin can convert this event",
        )


async def _validate_paid_by_member(
    db: AsyncSession, event: Event, payload: EventConvertRequest
) -> None:
    """Validate paid_by_member_id is a tenant member."""
    paid_by_stmt = select(TenantMember.id).where(
        TenantMember.id == payload.paid_by_member_id,
        TenantMember.tenant_id == event.tenant_id,
    )
    if (await db.execute(paid_by_stmt)).scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="paid_by_member_id is not a member of this tenant",
        )


def _validate_custom_split(payload: EventConvertRequest, voter_keys: set[str]) -> None:
    """Validate the custom split amounts against the voter set and total."""
    if not payload.custom_amounts:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="custom_amounts required for custom split",
        )
    provided_keys = set(payload.custom_amounts.keys())
    if provided_keys != voter_keys:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="custom_amounts keys must match voter member IDs exactly",
        )
    if any(amount < 0 for amount in payload.custom_amounts.values()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="custom_amounts must not be negative",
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


def _validate_percentage_split(
    payload: EventConvertRequest, voter_keys: set[str]
) -> None:
    """Validate the percentage split against the voter set and the 100% total."""
    if not payload.percentages:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="percentages required for percentage split",
        )
    provided_keys = set(payload.percentages.keys())
    if provided_keys != voter_keys:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="percentages keys must match voter member IDs exactly",
        )
    if any(pct < 0 for pct in payload.percentages.values()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="percentages must not be negative",
        )
    total_pct = sum(payload.percentages.values())
    if total_pct != 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Percentages must sum to 100 (got {total_pct})",
        )


def _validate_split_math(
    payload: EventConvertRequest, voter_ids: list[uuid.UUID]
) -> None:
    """Validate split math for the split types that carry their own amounts."""
    if payload.split_type == "custom":
        _validate_custom_split(payload, {str(v) for v in voter_ids})
    elif payload.split_type == "percentage":
        _validate_percentage_split(payload, {str(v) for v in voter_ids})


def _resolve_split_parameters(
    payload: EventConvertRequest, voter_ids: list[uuid.UUID]
) -> tuple[
    list[uuid.UUID],
    Literal["equal", "custom", "percentage"],
    dict[str, int] | None,
    dict[str, int] | None,
]:
    """Resolve voter members (handle host_pays_all which has no voters)."""
    if payload.split_type == "host_pays_all":
        return [payload.paid_by_member_id], "equal", None, None
    custom_amounts = payload.custom_amounts if payload.split_type == "custom" else None
    percentages = payload.percentages if payload.split_type == "percentage" else None
    return voter_ids, payload.split_type, custom_amounts, percentages


def _build_line_items_data(
    payload: EventConvertRequest,
    participant_ids: list[uuid.UUID],
    line_split_type: Literal["equal", "custom", "percentage"],
    custom_amounts: dict[str, int] | None,
    percentages: dict[str, int] | None,
) -> list[dict]:
    """Build the CashOut line items payload for the event expense."""
    return [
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


async def _dispatch_conversion_notifications(
    db: AsyncSession,
    event: Event,
    cash_out_id: uuid.UUID,
    payload: EventConvertRequest,
) -> None:
    """Dispatch notifications (best-effort, do not block conversion)."""
    try:
        outbox = NotificationOutbox(db)
        deep_link = f"/t/{event.tenant_id}/finance?cashOut={cash_out_id}"
        notified: set[uuid.UUID] = set()
        voter_member_ids = {v.voter_member_id for v in event.votes}
        voter_member_ids.add(payload.paid_by_member_id)
        for member_id in voter_member_ids:
            if member_id in notified:
                continue
            notified.add(member_id)
            await outbox.enqueue(
                tenant_id=event.tenant_id,
                member_id=member_id,
                type="event_converted",
                title=f"Event '{event.title}' converted",
                message=(
                    f"The event '{event.title}' has been converted to a shared "
                    f"expense. Tap to view."
                ),
                notif_metadata={"deep_link": deep_link},
                channels=("in_app", "telegram", "email"),
            )
    except Exception:
        # Notifications are best-effort; conversion has already been persisted
        pass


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
    event = await _load_convertible_event(db, event_id, requester_member)

    await _validate_paid_by_member(db, event, payload)

    if payload.line_items is not None:
        # The event sheet reuses the normal cash-out editor. Its line items
        # are already validated by the CashOut service, including tenant
        # membership, split math and discounts.
        line_items_data = [item.model_dump() for item in payload.line_items]
        if not line_items_data:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="At least one line item is required",
            )
    else:
        # Legacy single-line path: only affirmative RSVPs are billed. A "no"
        # is a decline, not an attendance.
        attendee_ids = sorted(
            {
                vote.voter_member_id
                for vote in event.votes
                if (vote.vote_kind or "yes") == "yes"
            }
        )
        if payload.split_type != "host_pays_all" and not attendee_ids:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No attending members — cannot convert with non-host split",
            )
        if payload.total_amount is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="total_amount is required without line_items",
            )

        _validate_split_math(payload, attendee_ids)

        (
            participant_ids,
            line_split_type,
            custom_amounts,
            percentages,
        ) = _resolve_split_parameters(payload, attendee_ids)

        line_items_data = _build_line_items_data(
            payload,
            participant_ids,
            line_split_type,
            custom_amounts,
            percentages,
        )

    cash_out_service = new_cash_out_service(db)
    cash_out = await cash_out_service.create(
        tenant_id=event.tenant_id,
        created_by=requester_member.id,
        paid_by=payload.paid_by_member_id,
        title=payload.title or event.title,
        category=payload.category,
        line_items_data=line_items_data,
        notes=payload.notes,
        discount_amount=payload.discount_amount,
    )

    event.cash_out_id = cash_out.id
    event.host_paid_by_member_id = payload.paid_by_member_id
    event.status = "converted"
    event.converted_at = now_utc()
    await db.flush()
    await db.refresh(event)

    # Re-fetch with votes eager-loaded
    event_stmt = (
        select(Event).where(Event.id == event_id).options(selectinload(Event.votes))
    )
    event = (await db.execute(event_stmt)).scalar_one()

    detail = await _build_event_detail(db, event, requester_member.id)

    await _dispatch_conversion_notifications(db, event, cash_out.id, payload)

    return detail, cash_out.id
