"""MCP tools for member management, backed by the backend API."""

from __future__ import annotations

from courtpay_mcp import backend
from courtpay_mcp.tools._member_resolver import resolve_member
from courtpay_mcp.tools._response import fail, ok
from courtpay_mcp.tenant_context import get_member_id

SELF_ALIASES = frozenset({"", "me", "self", "tôi", "toi", "mình"})


def _member_summary(member: dict) -> dict:
    return {
        "id": str(member["id"]),
        "name": member["name"],
        "phone": member.get("phone"),
        "email": member.get("email"),
        "balance": member.get("balance", 0),
        "role": member.get("role", "member"),
    }


async def list_members(tenant_id: str, search: str | None = None) -> dict:
    """List all active members with their balances."""
    rows = await backend.paginate(
        f"/api/tenants/{tenant_id}/members",
        params={"q": search} if search else None,
        tenant_id=tenant_id,
    )
    items = [_member_summary(m) for m in rows if not m.get("archived_at")]
    return ok(f"{len(items)} member(s) found", {"members": items})


async def get_balance(
    tenant_id: str, member_name: str | None = None
) -> dict:
    """Get a member's balance by name/ID, or the caller's own when omitted."""
    text = (member_name or "").strip()
    if not text or text.lower() in SELF_ALIASES:
        own_id = get_member_id()
        member = await backend.request(
            "GET",
            f"/api/tenants/{tenant_id}/members/{own_id}",
            tenant_id=tenant_id,
            member_id=own_id,
        )
    else:
        # The resolve endpoint returns identity only; list with the same
        # query (readable by every active member) carries the balance.
        rows = await backend.paginate(
            f"/api/tenants/{tenant_id}/members",
            params={"q": text},
            tenant_id=tenant_id,
        )
        member = next(
            (
                row
                for row in rows
                if row.get("name") == text or str(row.get("id")) == text
            ),
            None,
        )
        if member is None:
            raise ValueError(f"Member '{member_name}' not found.")

    return ok(
        f"{member['name']}'s balance: {int(member.get('balance', 0)):,} VND",
        {
            "id": str(member["id"]),
            "name": member["name"],
            "balance": member.get("balance", 0),
        },
    )


async def add_member(
    tenant_id: str,
    name: str,
    phone: str | None = None,
    email: str | None = None,
    *,
    requester_member_id: str | None = None,
) -> dict:
    """Add a new member to the group. Backend enforces admin/owner and issues a PIN."""
    if not phone and not email:
        return fail("A phone number or email is required.")

    payload: dict = {"name": name}
    if phone:
        payload["phone"] = phone
    if email:
        payload["email"] = email
    member = await backend.request(
        "POST",
        f"/api/tenants/{tenant_id}/members",
        json=payload,
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )

    data = {
        "id": str(member["id"]),
        "name": member["name"],
        "balance": member.get("balance", 0),
        "role": member.get("role", "member"),
    }
    message = f"Member '{name}' added successfully."
    pin = member.get("pin")
    if pin:
        data["pin"] = pin
        message += f" Share this PIN with the member: {pin}"
    return ok(message, data)


async def update_member(
    tenant_id: str,
    member_identifier: str,
    name: str | None = None,
    role: str | None = None,
    phone: str | None = None,
    *,
    requester_member_id: str | None = None,
) -> dict:
    """Update a member's details. Backend enforces admin/owner and role rules."""
    if name is None and role is None and phone is None:
        return fail("No changes specified.")

    resolved = await resolve_member(
        tenant_id, member_identifier, member_id=requester_member_id
    )
    payload = {
        key: value
        for key, value in {"name": name, "role": role, "phone": phone}.items()
        if value is not None
    }
    member = await backend.request(
        "PATCH",
        f"/api/tenants/{tenant_id}/members/{resolved['id']}",
        json=payload,
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return ok(
        f"Member '{member['name']}' updated.",
        {
            "id": str(member["id"]),
            "name": member["name"],
            "role": member.get("role", resolved.get("role", "member")),
        },
    )


async def remove_member(
    tenant_id: str,
    member_identifier: str,
    *,
    requester_member_id: str | None = None,
) -> dict:
    """Archive a member from the group. Backend enforces ownership/pending rules."""
    resolved = await resolve_member(
        tenant_id, member_identifier, member_id=requester_member_id
    )
    await backend.request(
        "DELETE",
        f"/api/tenants/{tenant_id}/members/{resolved['id']}",
        tenant_id=tenant_id,
        member_id=requester_member_id,
    )
    return ok(
        f"Member '{resolved['name']}' removed from the group.",
        {
            "id": str(resolved["id"]),
            "name": resolved["name"],
            "removed": True,
        },
    )
