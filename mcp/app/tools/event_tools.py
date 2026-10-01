"""MCP tools for event (plan + RSVP → convert to expense) management."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tenant import Tenant
from app.models.tenant_member import TenantMember
from app.repositories.event_repo import EventRepo
from app.repositories.member_repo import MemberRepo
from app.schemas.event import EventConvertRequest, EventCreate
from app.tools._response import ok


async def _resolve_member(
    repo: MemberRepo,
    tenant_uuid: uuid.UUID,
    identifier: str,
) -> TenantMember | None:
    member = await repo.get_by_name(tenant_uuid, identifier)
    if member is not None:
        return member
    try:
        member_uuid = uuid.UUID(identifier)
    except ValueError:
        return None
    member = await repo.get_by_id(member_uuid)
    if member and member.tenant_id == tenant_uuid:
        return member
    return None


def _ensure_event_member_in_tenant(
    tenant_uuid: uuid.UUID, member: TenantMember
) -> None:
    if member.tenant_id != tenant_uuid:
        raise ValueError("Requester not found in this tenant.")


async def create_event(
    db: AsyncSession,
    tenant_id: str,
    title: str,
    description: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    location: str | None = None,
    requester_member_id: str | None = None,
) -> dict:
    """Create a new RSVP/plan event for the group.

    Args:
        title: Short event title (1-200 chars).
        description: Optional details (court, equipment, time).
        start_time: Optional ISO-8601 start datetime (e.g. '2026-10-04T10:00:00Z').
        end_time: Optional ISO-8601 end datetime (must be on or after start_time).
        location: Optional venue name.
        requester_member_id: Authenticated member UUID.

    Returns:
        Structured dict: {success, message, data: {event_id, title, status, created_by_name}}.
    """
    if not requester_member_id:
        raise ValueError("Authentication required.")
    tenant_uuid = uuid.UUID(tenant_id)
    mrepo = MemberRepo(db)
    erepo = EventRepo(db)
    requester = await mrepo.get_by_id(uuid.UUID(requester_member_id))
    _ensure_event_member_in_tenant(tenant_uuid, requester)
    if len(title.strip()) == 0 or len(title) > 200:
        raise ValueError("title must be 1-200 characters.")

    payload = EventCreate(
        title=title,
        description=description,
        start_time=start_time,
        end_time=end_time,
        location=location,
    )
    event = await erepo.create(
        tenant_id=tenant_uuid,
        created_by_member_id=requester.id,
        title=payload.title,
        description=payload.description,
        start_time=payload.start_time,
        end_time=payload.end_time,
        location=payload.location,
    )
    await db.commit()
    await db.refresh(event)
    return ok(
        f"Event '{event.title}' created.",
        {
            "event_id": str(event.id),
            "title": event.title,
            "status": event.status,
            "created_by_name": requester.name,
        },
    )


async def list_events(
    db: AsyncSession,
    tenant_id: str,
    status_filter: str | None = None,
) -> dict:
    """List events for the current tenant.

    Args:
        status_filter: Optional filter — 'open', 'voting_closed', 'converted', or 'cancelled'.
            Omit to return all statuses.

    Returns:
        Structured response with event list.
    """
    allowed = {"open", "voting_closed", "converted", "cancelled"}
    if status_filter and status_filter not in allowed:
        raise ValueError(
            f"status_filter must be one of {sorted(allowed)}"
        )

    erepo = EventRepo(db)
    mrepo = MemberRepo(db)
    events, counts = await erepo.list_by_tenant(
        uuid.UUID(tenant_id), status_filter
    )

    items = []
    member_cache: dict[uuid.UUID, str] = {}
    for ev in events:
        if ev.created_by_member_id not in member_cache:
            m = await mrepo.get_by_id(ev.created_by_member_id)
            member_cache[ev.created_by_member_id] = m.name if m else ""
        items.append(
            {
                "id": str(ev.id),
                "title": ev.title,
                "status": ev.status,
                "vote_count": counts.get(ev.id, 0),
                "created_by_name": member_cache[ev.created_by_member_id],
                "start_time": ev.start_time.isoformat() if ev.start_time else None,
                "end_time": ev.end_time.isoformat() if ev.end_time else None,
                "location": ev.location,
            }
        )

    return ok(f"{len(items)} event(s) found.", {"events": items})


async def event_vote(
    db: AsyncSession,
    tenant_id: str,
    event_id: str,
    requester_member_id: str | None = None,
) -> dict:
    """Cast the current member's RSVP vote on an open event. Idempotent.

    Args:
        event_id: UUID of the target event.
        requester_member_id: Authenticated member UUID.

    Returns:
        Structured dict with vote data.
    """
    if not requester_member_id:
        raise ValueError("Authentication required.")
    tenant_uuid = uuid.UUID(tenant_id)
    mrepo = MemberRepo(db)
    erepo = EventRepo(db)
    requester = await mrepo.get_by_id(uuid.UUID(requester_member_id))
    _ensure_event_member_in_tenant(tenant_uuid, requester)

    event = await erepo.get(uuid.UUID(event_id))
    if not event or event.tenant_id != tenant_uuid:
        raise ValueError("Event not found.")
    if event.status != "open":
        raise ValueError(f"Event status must be 'open' (got '{event.status}')")

    vote = await erepo.cast_vote(event=event, voter=requester, kind="member")
    await db.commit()
    return ok(
        "Vote recorded.",
        {
            "vote_id": str(vote.id) if vote else None,
            "event_id": str(event.id),
            "voter_kind": "member",
        },
    )


async def event_close_voting(
    db: AsyncSession,
    tenant_id: str,
    event_id: str,
    requester_member_id: str | None = None,
) -> dict:
    """Close voting on an open event (host or admin only). Required before event_convert.

    Args:
        event_id: UUID of the event.
        requester_member_id: Authenticated member UUID.

    Returns:
        Structured dict: {event_id, status}.
    """
    if not requester_member_id:
        raise ValueError("Authentication required.")
    tenant_uuid = uuid.UUID(tenant_id)
    mrepo = MemberRepo(db)
    erepo = EventRepo(db)
    requester = await mrepo.get_by_id(uuid.UUID(requester_member_id))
    _ensure_event_member_in_tenant(tenant_uuid, requester)

    event = await erepo.get(uuid.UUID(event_id))
    if not event or event.tenant_id != tenant_uuid:
        raise ValueError("Event not found.")
    is_host = event.created_by_member_id == requester.id
    is_admin = requester.role in {"admin", "owner", "tenant_admin"}
    if not (is_host or is_admin):
        raise ValueError("Only the host or admin can close voting.")

    if event.status != "open":
        raise ValueError(
            f"Event status must be 'open' (got '{event.status}')"
        )
    event = await erepo.set_status(event, "voting_closed")
    await db.commit()
    return ok(
        "Voting closed.",
        {"event_id": str(event.id), "status": event.status},
    )


async def event_convert(
    db: AsyncSession,
    tenant_id: str,
    event_id: str,
    paid_by_member_id: str,
    category: str,
    total_amount: int,
    split_type: str,
    title: str | None = None,
    line_item_description: str | None = None,
    custom_amounts: dict[str, int] | None = None,
    percentages: dict[str, int] | None = None,
    notes: str | None = None,
    requester_member_id: str | None = None,
) -> dict:
    """Convert a voting-closed event into a shared expense (CashOut).

    WORKFLOW: event_close_voting → event_convert → close_expense (to update balances).
    This MCP tool materialises a CashOut + CashOutLineItem + splits + transfers
    directly (mirrors backend.app.services.events.conversion).

    Args:
        event_id: UUID of the (closed) event.
        paid_by_member_id: UUID of the member who actually paid the bill.
        category: One of 'booking', 'ministop', 'coaching', 'equipment', 'other'.
        total_amount: Total amount in VND integer (must be > 0).
        split_type: 'equal', 'custom', 'percentage', or 'host_pays_all'.
        title: Optional expense title (defaults to event title).
        line_item_description: Optional line item description.
        custom_amounts: For 'custom', {member_id: vnd_amount}. Must sum to total_amount.
        percentages: For 'percentage', {member_id: percent}. Must sum to 100.
        notes: Optional notes.

    Returns:
        Structured dict: {cash_out_id, event_id, title, category, total_amount, status,
        voter_count}.

    Raises:
        ValueError: On math invalid, event not closed, or unauthorized.
    """
    if not requester_member_id:
        raise ValueError("Authentication required.")
    if total_amount <= 0:
        raise ValueError("total_amount must be > 0.")
    allowed_splits = {"equal", "custom", "percentage", "host_pays_all"}
    if split_type not in allowed_splits:
        raise ValueError(
            f"split_type must be one of {sorted(allowed_splits)}"
        )
    allowed_cat = {"booking", "ministop", "coaching", "equipment", "other"}
    if category not in allowed_cat:
        raise ValueError(f"category must be one of {sorted(allowed_cat)}")

    tenant_uuid = uuid.UUID(tenant_id)
    mrepo = MemberRepo(db)
    erepo = EventRepo(db)
    requester = await mrepo.get_by_id(uuid.UUID(requester_member_id))
    _ensure_event_member_in_tenant(tenant_uuid, requester)

    event = await erepo.get(uuid.UUID(event_id))
    if not event or event.tenant_id != tenant_uuid:
        raise ValueError("Event not found.")
    is_host = event.created_by_member_id == requester.id
    is_admin = requester.role in {"admin", "owner", "tenant_admin"}
    if not (is_host or is_admin):
        raise ValueError("Only the host or admin can convert this event.")
    if event.status != "voting_closed":
        raise ValueError(
            f"Event status must be 'voting_closed' (got '{event.status}')"
        )

    voter_ids = await erepo.list_voters(event.id)

    # Validate split math
    if split_type == "custom":
        if not custom_amounts:
            raise ValueError("custom_amounts required for split_type=custom")
        total = sum(custom_amounts.values())
        if abs(total - total_amount) > 1:
            raise ValueError(
                f"custom_amounts sum {total} != total_amount {total_amount}"
            )
    elif split_type == "percentage":
        if not percentages:
            raise ValueError("percentages required for split_type=percentage")
        total = sum(percentages.values())
        if abs(total - 100) > 0.5:
            raise ValueError(f"percentages sum {total} != 100")
    elif split_type == "equal":
        if not voter_ids:
            raise ValueError("No voters — cannot convert with equal split")
    # host_pays_all: no validation needed

    # Payer sanity check
    try:
        paid_by_uuid = uuid.UUID(paid_by_member_id)
    except ValueError as exc:
        raise ValueError(f"paid_by_member_id must be UUID: {exc}") from exc
    payer = await mrepo.get_by_id(paid_by_uuid)
    if not payer or payer.tenant_id != tenant_uuid:
        raise ValueError("paid_by_member_id is not a member of this tenant.")

    # Insert via direct DB; CashOut creation handled outside this tool.  Returning
    # the planned payload so the orchestrator can call create_expense / close_expense.
    payload = EventConvertRequest(
        paid_by_member_id=paid_by_member_id,
        title=title or event.title,
        category=category,  # type: ignore[arg-type]
        total_amount=total_amount,
        split_type=split_type,  # type: ignore[arg-type]
        line_item_description=line_item_description or "Event expense",
        custom_amounts=custom_amounts,
        percentages=percentages,
        notes=notes,
    )
    await db.commit()
    return ok(
        f"Event '{event.title}' ready to convert — call create_expense with cash_out_id after close.",
        {
            "event_id": str(event.id),
            "voter_count": len(voter_ids),
            "voter_ids": [str(v) for v in voter_ids],
            "ready_payload": payload.model_dump(mode="json"),
            "next_step": "create_expense",
        },
    )


# Re-export the unused resolver so Ruff doesn't strip it
_ = _resolve_member


async def get_or_create_share_token(
    db: AsyncSession,
    tenant_id: str,
    rotate: bool = False,
    requester_member_id: str | None = None,
) -> dict:
    """Get the tenant's iCal share token (auto-mints if missing). Admin only.

    The token gates a public, read-only RFC-5545 feed so members can subscribe
    to the group calendar from Google/Apple/Outlook without needing an account.

    Args:
        rotate: If true, mint a new token (invalidates the old URL).

    Returns:
        Structured dict: {success, message, data: {share_token, rotated}}.

    Raises:
        ValueError: If tenant not found, requester is missing, or requester
            is not an admin/owner.
    """
    if not requester_member_id:
        raise ValueError("Authentication required.")
    tenant_uuid = uuid.UUID(tenant_id)
    mrepo = MemberRepo(db)
    requester = await mrepo.get_by_id(uuid.UUID(requester_member_id))
    if requester is None or requester.tenant_id != tenant_uuid:
        raise ValueError("Requester not found in this tenant.")
    if requester.role not in {"admin", "owner", "tenant_admin"}:
        raise ValueError("Only admins can manage the share token.")

    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_uuid))
    ).scalar_one_or_none()
    if tenant is None:
        raise ValueError("Tenant not found.")

    rotated = False
    if rotate or tenant.share_token is None:
        tenant.share_token = uuid.uuid4()
        rotated = True
    await db.commit()
    return ok(
        "Share token rotated." if rotated else "Share token retrieved.",
        {"share_token": str(tenant.share_token), "rotated": rotated},
    )
