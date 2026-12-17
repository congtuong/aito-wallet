"""Event and calendar MCP adapters for the backend API."""

from __future__ import annotations

from uuid import UUID

from courtpay_mcp import backend
from courtpay_mcp.tools._member_resolver import resolve_member_id
from courtpay_mcp.tools._response import ok


async def create_event(
    tenant_id: str,
    title: str,
    description: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    location: str | None = None,
    *,
    requester_member_id: str | None = None,
) -> dict:
    event = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/events",
        json={
            "title": title.strip(),
            "description": description,
            "start_time": start_time,
            "end_time": end_time,
            "location": location,
        },
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    event["event_id"] = event["id"]
    return ok(f"Event '{event['title']}' created.", event)


async def list_events(tenant_id: str, status_filter: str | None = None) -> dict:
    allowed = {"open", "voting_closed", "converted", "cancelled"}
    if status_filter and status_filter not in allowed:
        raise ValueError(f"status_filter must be one of {sorted(allowed)}")
    events = await backend.paginate(
        f"/api/tenants/{tenant_id}/events",
        params={"status": status_filter},
        tenant_id=tenant_id,
    )
    return ok(f"{len(events)} event(s) found.", {"events": events})


async def event_vote(
    tenant_id: str,
    event_id: str,
    *,
    requester_member_id: str | None = None,
) -> dict:
    vote = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/events/{UUID(event_id)}/vote",
        json={"vote_kind": "yes"},
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    vote["vote_id"] = vote["id"]
    return ok("Vote recorded.", vote)


async def event_close_voting(
    tenant_id: str,
    event_id: str,
    *,
    requester_member_id: str | None = None,
) -> dict:
    event = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/events/{UUID(event_id)}/close-voting",
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    event["event_id"] = event["id"]
    return ok("Voting closed.", event)


async def _split_by_member_id(
    tenant_id: str, values: dict[str, int], requester_member_id: str | None
) -> dict[str, int]:
    """The conversion endpoint matches split keys against affirmative voter UUIDs."""
    resolved = {}
    for identifier, amount in values.items():
        try:
            member_id = str(UUID(identifier))
        except ValueError:
            member_id = await resolve_member_id(
                tenant_id, identifier, member_id=requester_member_id
            )
        if member_id in resolved:
            raise ValueError(f"Duplicate split for member '{identifier}'.")
        resolved[member_id] = amount
    return resolved


async def event_convert(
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
    *,
    requester_member_id: str | None = None,
) -> dict:
    path = f"/api/tenants/{tenant_id}/events/{UUID(event_id)}/convert"
    payer_id = await resolve_member_id(
        tenant_id, paid_by_member_id, member_id=requester_member_id
    )
    payload = {
        "paid_by_member_id": payer_id,
        "category": category,
        "total_amount": total_amount,
        "split_type": split_type,
        "title": title,
        "notes": notes,
    }
    if line_item_description:
        payload["line_item_description"] = line_item_description
    if split_type == "custom" and custom_amounts:
        payload["custom_amounts"] = await _split_by_member_id(
            tenant_id, custom_amounts, requester_member_id
        )
    if split_type == "percentage" and percentages:
        payload["percentages"] = await _split_by_member_id(
            tenant_id, percentages, requester_member_id
        )
    result = await backend.request(
        "POST", path, json=payload, tenant_id=tenant_id, member_id=requester_member_id
    )
    event = result["event"]
    data = {
        "cash_out_id": result["cash_out_id"],
        "event_id": event["id"],
        "voter_count": sum(vote["vote_kind"] == "yes" for vote in event["votes"]),
    }
    message = f"Event '{event['title']}' converted to an expense."
    # The conversion returns the event's status, not the expense's. A failed
    # detail read must not turn a committed conversion into a failed write.
    try:
        expense = await backend.request(
            "GET",
            f"/api/tenants/{tenant_id}/cash-outs/{result['cash_out_id']}",
            tenant_id=tenant_id,
            member_id=requester_member_id,
        )
    except backend.BackendError as exc:
        return ok(f"{message} Could not fetch expense details: {exc}", data)
    for key in ("title", "category", "total_amount", "status"):
        data[key] = expense[key]
    return ok(message, data)


async def get_or_create_share_token(
    tenant_id: str,
    rotate: bool = False,
    *,
    requester_member_id: str | None = None,
) -> dict:
    path = f"/api/tenants/{tenant_id}/share-token"
    if not rotate:
        result = await backend.request(
            "GET", path, tenant_id=tenant_id, member_id=requester_member_id
        )
        if result["share_token"] is not None:
            return ok(
                "Share token retrieved.",
                {"share_token": result["share_token"], "rotated": False},
            )

    # As in the original tool, rotated indicates that a token was minted,
    # including the first issuance when the tenant did not have one.
    result = await backend.request(
        "POST", f"{path}/rotate", tenant_id=tenant_id, member_id=requester_member_id
    )
    return ok(
        "Share token rotated.", {"share_token": result["share_token"], "rotated": True}
    )
