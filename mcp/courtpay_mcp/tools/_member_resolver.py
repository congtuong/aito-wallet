"""Shared member resolver over the backend API.

Resolves an active member by exact name or tenant-scoped UUID through
``GET /api/tenants/{tenant_id}/members/resolve``. Kept in one place so every
tool resolves members identically and archived rows stay invisible.
"""

from __future__ import annotations

from typing import Any

from courtpay_mcp import backend


async def resolve_member(
    tenant_id: str,
    identifier: str,
    *,
    member_id: str | None = None,
) -> dict[str, Any]:
    """Resolve one active member by exact name or UUID."""
    if not identifier or not str(identifier).strip():
        raise ValueError("Member identifier is required.")
    data = await backend.request(
        "GET",
        f"/api/tenants/{tenant_id}/members/resolve",
        params={"name": str(identifier).strip()},
        tenant_id=tenant_id,
        member_id=member_id,
    )
    if not isinstance(data, dict) or not data.get("id"):
        raise ValueError(f"Member '{identifier}' not found.")
    return data


async def resolve_member_id(
    tenant_id: str,
    identifier: str,
    *,
    member_id: str | None = None,
) -> str:
    """Resolve one active member and return its UUID string."""
    data = await resolve_member(tenant_id, identifier, member_id=member_id)
    return str(data["id"])
