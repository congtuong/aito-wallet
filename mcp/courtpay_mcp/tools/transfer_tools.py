"""MCP transfer tools backed by the tenant's transfer API."""

from uuid import UUID

from courtpay_mcp import backend
from courtpay_mcp.tenant_context import get_member_id
from courtpay_mcp.tools._member_resolver import resolve_member, resolve_member_id
from courtpay_mcp.tools._response import ok


def _transfer_details(transfer: dict) -> dict:
    return {
        "transfer_id": transfer["id"],
        "amount": transfer["amount"],
        "description": transfer.get("description"),
        "status": transfer["status"],
    }


async def create_transfer(
    tenant_id: str,
    from_id: str,
    to_id: str,
    amount: int,
    description: str | None = None,
    created_by_id: str | None = None,
    *,
    requester_member_id: str | None = None,
) -> dict:
    """Resolve the parties and record a pending transfer as the caller."""
    sender = await resolve_member(tenant_id, from_id, member_id=requester_member_id)
    receiver = await resolve_member(tenant_id, to_id, member_id=requester_member_id)
    # The API derives audit identity from the caller, never from a tool argument.
    if created_by_id is not None:
        creator = await resolve_member_id(
            tenant_id, created_by_id, member_id=requester_member_id
        )
        if creator != (requester_member_id or get_member_id()):
            raise ValueError("Transfer creator must be the authenticated member.")

    transfer = await backend.request(
        "POST",
        f"/api/transfers/{tenant_id}",
        json={
            "from_member_id": sender["id"],
            "to_member_id": receiver["id"],
            "amount": amount,
            "description": description,
        },
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    data = _transfer_details(transfer)
    data["from_name"] = transfer.get("from_member_name") or sender["name"]
    data["to_name"] = transfer.get("to_member_name") or receiver["name"]
    return ok(
        f"Transfer created: {data['from_name']} -> {data['to_name']}: "
        f"{data['amount']:,} VND",
        data,
    )


async def list_transfers(
    tenant_id: str,
    status: str | None = None,
    from_name: str | None = None,
    to_name: str | None = None,
) -> dict:
    """List visible transfers, resolving each supplied filter before querying."""
    params = {}
    if status is not None:
        params["status"] = status
    if from_name is not None:
        params["from_member_id"] = await resolve_member_id(tenant_id, from_name)
    if to_name is not None:
        params["to_member_id"] = await resolve_member_id(tenant_id, to_name)
    rows = await backend.paginate(
        f"/api/transfers/{tenant_id}", params=params, tenant_id=tenant_id
    )

    # TransferResponse supplies names when the relationships were loaded.
    # Fetch the roster at most once, and only for missing names with an ID.
    names = {}
    if any(
        (row.get("from_member_id") and not row.get("from_member_name"))
        or (row.get("to_member_id") and not row.get("to_member_name"))
        for row in rows
    ):
        members = await backend.paginate(
            f"/api/tenants/{tenant_id}/members", tenant_id=tenant_id
        )
        names = {member["id"]: member["name"] for member in members}

    items = [
        {
            "id": row["id"],
            "from_name": row.get("from_member_name")
            or names.get(row.get("from_member_id"), "Unknown"),
            "to_name": row.get("to_member_name")
            or names.get(row.get("to_member_id"), "Unknown"),
            "amount": row["amount"],
            "description": row.get("description"),
            "status": row["status"],
        }
        for row in rows
    ]
    return ok(f"{len(items)} transfer(s) found", {"transfers": items})


async def update_transfer(
    tenant_id: str,
    transfer_id: str,
    amount: int | None = None,
    description: str | None = None,
    status: str | None = None,
    *,
    requester_member_id: str | None = None,
) -> dict:
    """Patch only the supplied fields of a manual transfer."""
    changes = {"amount": amount, "description": description, "status": status}
    transfer = await backend.request(
        "PATCH",
        f"/api/transfers/{tenant_id}/{UUID(transfer_id)}",
        json={key: value for key, value in changes.items() if value is not None},
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return ok(
        f"Transfer {transfer_id} updated successfully.", _transfer_details(transfer)
    )


async def delete_transfer(
    tenant_id: str,
    transfer_id: str,
    *,
    requester_member_id: str | None = None,
) -> dict:
    """Delete a transfer and let the backend recalculate balances."""
    await backend.request(
        "DELETE",
        f"/api/transfers/{tenant_id}/{UUID(transfer_id)}",
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return ok(
        "Transfer deleted and balances recalculated.",
        {"transfer_id": transfer_id, "deleted": True},
    )


async def get_open_transfers_by_status(tenant_id: str) -> dict:
    """Show tenant-wide gross counts and remaining amounts by open status."""
    summary = await backend.request(
        "GET", f"/api/transfers/{tenant_id}/debt-summary", tenant_id=tenant_id
    )
    groups = {
        status: {
            "count": summary[f"{status}_transfer_count"],
            "total": summary[f"{status}_transfer_amount"],
        }
        for status in ("pending", "progressing", "partially_paid")
    }
    total_open = sum(group["total"] for group in groups.values())
    return ok(
        f"Pending: {groups['pending']['count']}, "
        f"In progress: {groups['progressing']['count']}, "
        f"Partially paid: {groups['partially_paid']['count']}, "
        f"Total open: {total_open:,} VND",
        {**groups, "total_open": total_open},
    )
