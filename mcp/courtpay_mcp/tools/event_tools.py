"""MCP tools for event (plan + RSVP → convert to expense) management."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import get_args
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.models.event import Event
from courtpay_mcp.models.notification import Notification
from courtpay_mcp.models.tenant import Tenant
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
from courtpay_mcp.repositories.event_repo import EventRepo
from courtpay_mcp.repositories.member_repo import MemberRepo
from courtpay_mcp.schemas.event import EventConvertRequest, EventCreate, EventSplitType
from courtpay_mcp.tools._expense_shares import calculate_shares
from courtpay_mcp.tools._response import ok

_VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _pending_in_app_only() -> dict:
    """``delivery_status`` for an MCP-authored row: in-app only.

    MCP has no access to per-user channel preferences or the Telegram/SMTP
    reachability checks, so it must not enqueue external channels — those
    would be claimed by the backend worker and dead-lettered when the
    account has no link. In-app is the surface every member can read.
    """
    return {
        "in_app": {
            "status": "pending",
            "attempts": 0,
            "next_retry_at": None,
            "claim_id": None,
            "lease_expires_at": None,
            "delivered_at": None,
            "last_error": None,
        }
    }


def _format_event_when(value: datetime | None) -> str:
    """Render an event start time as `HH:MM DD/MM` in VN time, '' when unset."""
    if value is None:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(_VN_TZ).strftime("%H:%M %d/%m")


async def _notify_members_of_event(
    db: AsyncSession,
    *,
    event: Event,
    requester: TenantMember,
) -> None:
    """Insert a 'new event' in-app notification for every other active member.

    Runs before the tool's commit so the event and its notification rows are
    written atomically. The requester is skipped: they just created the event.
    """
    stmt = select(TenantMember).where(
        TenantMember.tenant_id == event.tenant_id,
        TenantMember.archived_at.is_(None),
        TenantMember.id != requester.id,
    )
    members = list((await db.execute(stmt)).scalars().all())
    if not members:
        return

    when = _format_event_when(event.start_time)
    at = f" vào {when}" if when else ""
    where = f" tại {event.location.strip()}" if (event.location or "").strip() else ""
    message = (
        f'{requester.name} vừa tạo sự kiện "{event.title}"{at}{where}. '
        "Bấm để xem và điểm danh."
    )
    metadata = {
        "event_id": str(event.id),
        "links": {
            "app": f"/t/{event.tenant_id}/events",
            "share": f"/t/{event.tenant_id}/share/events/{event.id}",
        },
    }
    vote_url = f"/api/tenants/{event.tenant_id}/events/{event.id}/vote"
    rsvp_actions = {
        "actions": [
            {
                "id": "join",
                "label": "Tham gia",
                "url": vote_url,
                "method": "POST",
                "variant": "primary",
                "payload": {"vote_kind": "yes"},
            },
            {
                "id": "decline",
                "label": "Không tham gia",
                "url": vote_url,
                "method": "POST",
                "variant": "outline",
                "payload": {"vote_kind": "no"},
            },
        ]
    }
    for member in members:
        row_metadata = dict(metadata)
        if member.user_id is not None:
            # The vote routes need an account; a ghost gets the link only.
            row_metadata.update(rsvp_actions)
        db.add(
            Notification(
                tenant_id=event.tenant_id,
                member_id=member.id,
                type="event_created",
                title=f"Sự kiện mới: {event.title}",
                message=message,
                notif_metadata=row_metadata,
                is_read=False,
                delivery_status=_pending_in_app_only(),
            )
        )
    await db.flush()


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
    await _notify_members_of_event(db, event=event, requester=requester)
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


def _validate_event_status_filter(status_filter: str | None) -> None:
    """Validate the optional status filter of an event listing."""
    allowed = {"open", "voting_closed", "converted", "cancelled"}
    if status_filter and status_filter not in allowed:
        raise ValueError(
            f"status_filter must be one of {sorted(allowed)}"
        )


async def _resolve_event_creator_name(
    mrepo: MemberRepo,
    member_cache: dict[uuid.UUID, str],
    member_id: uuid.UUID,
) -> str:
    """Resolve (and cache) the display name of an event creator."""
    if member_id not in member_cache:
        m = await mrepo.get_by_id(member_id)
        member_cache[member_id] = m.name if m else ""
    return member_cache[member_id]


async def _serialize_event(
    ev: Event,
    counts: dict[uuid.UUID, int],
    mrepo: MemberRepo,
    member_cache: dict[uuid.UUID, str],
) -> dict:
    """Serialize one event row into its model-facing dict shape."""
    return {
        "id": str(ev.id),
        "title": ev.title,
        "status": ev.status,
        "vote_count": counts.get(ev.id, 0),
        "created_by_name": await _resolve_event_creator_name(
            mrepo, member_cache, ev.created_by_member_id
        ),
        "start_time": ev.start_time.isoformat() if ev.start_time else None,
        "end_time": ev.end_time.isoformat() if ev.end_time else None,
        "location": ev.location,
    }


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
    _validate_event_status_filter(status_filter)

    erepo = EventRepo(db)
    mrepo = MemberRepo(db)
    events, counts = await erepo.list_by_tenant(
        uuid.UUID(tenant_id), status_filter
    )

    items = []
    member_cache: dict[uuid.UUID, str] = {}
    for ev in events:
        items.append(await _serialize_event(ev, counts, mrepo, member_cache))

    return ok(f"{len(items)} event(s) found.", {"events": items})


async def _load_tenant_event(
    erepo: EventRepo,
    tenant_uuid: uuid.UUID,
    event_id: str,
    *,
    for_update: bool = False,
) -> Event:
    """Load an event and ensure it belongs to the given tenant."""
    loader = erepo.get_for_update if for_update else erepo.get
    event = await loader(uuid.UUID(event_id))
    if not event or event.tenant_id != tenant_uuid:
        raise ValueError("Event not found.")
    return event


def _ensure_event_status(event: Event, expected: str) -> None:
    """Ensure the event is in the expected lifecycle status."""
    if event.status != expected:
        raise ValueError(
            f"Event status must be '{expected}' (got '{event.status}')"
        )


def _is_event_host_or_admin(event: Event, requester: TenantMember) -> bool:
    """Tell whether the requester hosts the event or is a tenant admin."""
    return (
        event.created_by_member_id == requester.id
        or requester.role in {"admin", "owner", "tenant_admin"}
    )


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

    event = await _load_tenant_event(erepo, tenant_uuid, event_id)
    _ensure_event_status(event, "open")

    vote = await erepo.cast_vote(event=event, voter=requester, vote_kind="yes")
    await db.commit()
    return ok(
        "Vote recorded.",
        {
            "vote_id": str(vote.id) if vote else None,
            "event_id": str(event.id),
            "vote_kind": "yes",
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

    event = await _load_tenant_event(erepo, tenant_uuid, event_id)
    if not _is_event_host_or_admin(event, requester):
        raise ValueError("Only the host or admin can close voting.")

    _ensure_event_status(event, "open")
    event = await erepo.set_status(event, "voting_closed")
    await db.commit()
    return ok(
        "Voting closed.",
        {"event_id": str(event.id), "status": event.status},
    )


def _validate_event_convert_arguments(
    total_amount: int,
    split_type: str,
    category: str,
) -> None:
    """Validate the caller-supplied arguments of an event conversion."""
    if total_amount <= 0:
        raise ValueError("total_amount must be > 0.")
    # Single source of truth: the EventSplitType Literal.
    allowed_splits = set(get_args(EventSplitType))
    if split_type not in allowed_splits:
        raise ValueError(
            f"split_type must be one of {sorted(allowed_splits)}"
        )
    allowed_cat = {"booking", "ministop", "coaching", "equipment", "other"}
    if category not in allowed_cat:
        raise ValueError(f"category must be one of {sorted(allowed_cat)}")


async def _load_convertible_event(
    erepo: EventRepo,
    tenant_uuid: uuid.UUID,
    event_id: str,
    requester: TenantMember,
):
    """Load the event to convert and check the requester may convert it."""
    event = await _load_tenant_event(erepo, tenant_uuid, event_id, for_update=True)
    if not _is_event_host_or_admin(event, requester):
        raise ValueError("Only the host or admin can convert this event.")
    _ensure_event_status(event, "voting_closed")
    return event


def _validate_custom_split_amounts(
    total_amount: int,
    custom_amounts: dict[str, int] | None,
) -> None:
    """Validate the custom split amounts against the total amount."""
    if not custom_amounts:
        raise ValueError("custom_amounts required for split_type=custom")
    total = sum(custom_amounts.values())
    if abs(total - total_amount) > 1:
        raise ValueError(
            f"custom_amounts sum {total} != total_amount {total_amount}"
        )


def _validate_split_percentages(
    percentages: dict[str, int] | None,
) -> None:
    """Validate the percentage split adds up to 100%."""
    if not percentages:
        raise ValueError("percentages required for split_type=percentage")
    total = sum(percentages.values())
    if abs(total - 100) > 0.5:
        raise ValueError(f"percentages sum {total} != 100")


def _validate_equal_split_voters(voter_ids: list) -> None:
    """Validate the equal split has at least one voter."""
    if not voter_ids:
        raise ValueError("No voters — cannot convert with equal split")


def _validate_event_convert_split_math(
    split_type: str,
    total_amount: int,
    custom_amounts: dict[str, int] | None,
    percentages: dict[str, int] | None,
    voter_ids: list,
) -> None:
    """Validate the split math of an event conversion."""
    if split_type == "custom":
        _validate_custom_split_amounts(total_amount, custom_amounts)
    elif split_type == "percentage":
        _validate_split_percentages(percentages)
    elif split_type == "equal":
        _validate_equal_split_voters(voter_ids)
    # host_pays_all: no validation needed


async def _resolve_event_convert_payer(
    mrepo: MemberRepo,
    tenant_uuid: uuid.UUID,
    paid_by_member_id: str,
) -> TenantMember:
    """Resolve the member who paid the bill of the event."""
    # Payer sanity check
    try:
        paid_by_uuid = uuid.UUID(paid_by_member_id)
    except ValueError as exc:
        raise ValueError(f"paid_by_member_id must be UUID: {exc}") from exc
    payer = await mrepo.get_by_id(paid_by_uuid)
    if not payer or payer.tenant_id != tenant_uuid:
        raise ValueError("paid_by_member_id is not a member of this tenant.")
    return payer


def _build_conversion_shares(
    payload: EventConvertRequest,
    voter_ids: list[uuid.UUID],
) -> dict[str, int]:
    """Resolve the participants and their share amounts for the conversion."""
    if payload.split_type == "host_pays_all":
        # The host carries the whole expense: one participant, no voters.
        participant_ids = [str(payload.paid_by_member_id)]
        split_type = "equal"
        custom_splits = None
    else:
        participant_ids = [str(v) for v in voter_ids]
        split_type = payload.split_type
        custom_splits = (
            payload.custom_amounts
            if split_type == "custom"
            else payload.percentages
            if split_type == "percentage"
            else None
        )
    return calculate_shares(
        payload.total_amount, participant_ids, split_type, custom_splits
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

    WORKFLOW: event_close_voting → event_convert → approve_expense (participants) → close_expense (to update balances).
    This MCP tool materialises a CashOut + CashOutLineItem + splits, persists
    the event → cash-out link (mirrors backend.app.services.events.conversion).
    Settlement transfers are created when the expense is closed.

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
    _validate_event_convert_arguments(total_amount, split_type, category)

    tenant_uuid = uuid.UUID(tenant_id)
    mrepo = MemberRepo(db)
    erepo = EventRepo(db)
    requester = await mrepo.get_by_id(uuid.UUID(requester_member_id))
    _ensure_event_member_in_tenant(tenant_uuid, requester)

    event = await _load_convertible_event(
        erepo, tenant_uuid, event_id, requester
    )

    attendee_ids = await erepo.list_attendees(event.id)

    # Validate split math against the members who are actually coming.
    _validate_event_convert_split_math(
        split_type, total_amount, custom_amounts, percentages, attendee_ids
    )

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

    payer = await _resolve_event_convert_payer(
        mrepo, tenant_uuid, payload.paid_by_member_id
    )
    shares = _build_conversion_shares(payload, attendee_ids)

    cash_out_repo = CashOutRepo(db)
    cash_out = await cash_out_repo.create_with_line_items(
        tenant_id=tenant_uuid,
        created_by=requester.id,
        paid_by=payer.id,
        title=payload.title or event.title,
        category=payload.category,
        line_items_data=[
            {
                "description": payload.line_item_description or "Event expense",
                "quantity": 1,
                "unit_price": payload.total_amount,
                "participant_shares": {
                    uuid.UUID(pid): amount for pid, amount in shares.items()
                },
            }
        ],
        notes=payload.notes,
    )

    # Same rule as the web app: when the payer is the only member with a
    # share there is nobody to approve, so the expense closes immediately
    # and its settlement transfers exist. Without this the agent leaves a
    # pending expense that no participant can ever approve.
    positive_ids = {
        uuid.UUID(pid) for pid, amount in shares.items() if amount > 0
    }
    if positive_ids == {payer.id}:
        cash_out = await cash_out_repo.close_and_update_balances(
            cash_out.id, tenant_uuid
        )

    # Persist the conversion: the event points at its expense from now on.
    event.cash_out_id = cash_out.id
    event.host_paid_by_member_id = payer.id
    event.status = "converted"
    event.converted_at = datetime.now(timezone.utc)
    await db.commit()

    return ok(
        f"Event '{event.title}' converted to an expense.",
        {
            "cash_out_id": str(cash_out.id),
            "event_id": str(event.id),
            "title": cash_out.title,
            "category": cash_out.category,
            "total_amount": cash_out.total_amount,
            "status": cash_out.status,
            "voter_count": len(attendee_ids),
        },
    )


# Re-export the unused resolver so Ruff doesn't strip it
_ = _resolve_member


def _ensure_share_token_admin(
    requester: TenantMember | None,
    tenant_uuid: uuid.UUID,
) -> None:
    """Ensure the requester exists in the tenant and may manage share tokens."""
    if requester is None or requester.tenant_id != tenant_uuid:
        raise ValueError("Requester not found in this tenant.")
    if requester.role not in {"admin", "owner", "tenant_admin"}:
        raise ValueError("Only admins can manage the share token.")


async def _load_tenant_by_id(
    db: AsyncSession,
    tenant_uuid: uuid.UUID,
) -> Tenant:
    """Load the tenant row, raising when it does not exist."""
    tenant = (
        await db.execute(select(Tenant).where(Tenant.id == tenant_uuid))
    ).scalar_one_or_none()
    if tenant is None:
        raise ValueError("Tenant not found.")
    return tenant


def _mint_share_token(tenant: Tenant, rotate: bool) -> bool:
    """Mint a new share token when rotating or when none exists yet."""
    if rotate or tenant.share_token is None:
        tenant.share_token = uuid.uuid4()
        return True
    return False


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
    _ensure_share_token_admin(requester, tenant_uuid)

    tenant = await _load_tenant_by_id(db, tenant_uuid)

    rotated = _mint_share_token(tenant, rotate)
    await db.commit()
    return ok(
        "Share token rotated." if rotated else "Share token retrieved.",
        {"share_token": str(tenant.share_token), "rotated": rotated},
    )
