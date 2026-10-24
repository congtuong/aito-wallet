"""Service-to-service authentication for internal callers.

The MCP server calls this API as an *internal service* rather than as a
user. It has no user JWT to present (the Telegram entry path carries
none), so it authenticates with a shared secret and names the member it
acts on behalf of:

    X-Service-Key: <SERVICE_API_KEY>   proves the caller is the internal service
    X-Tenant-Id:  <tenant uuid>       the tenant the call is scoped to
    X-Member-Id:  <member uuid>       the acting member

The secret proves *who* is calling. It grants no authority by itself:
the acting member is re-read from this service's own database, must
belong to the tenant the route is scoped to, and must not be archived.
A forged or stale member id therefore cannot widen the caller's rights,
and the role checks (``get_admin_member`` and friends) keep working
unchanged — they read the role off the member row this module resolves.

The tenant is taken from the route path, not from a header: the path is
what the call is scoped to, so a header could only ever disagree with
it.

When ``SERVICE_API_KEY`` is not configured the service path is disabled:
a request carrying ``X-Service-Key`` is rejected, never silently
downgraded to an anonymous request.
"""

from __future__ import annotations

import hmac
import uuid

from fastapi import HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.config import settings
from courtpay.models.tenant_member import TenantMember
from courtpay.shared.http_errors import unauthorized
from courtpay.shared.repository import SQLAlchemyRepository

SERVICE_KEY_HEADER = "X-Service-Key"  # pragma: allowlist secret
ACTOR_TENANT_HEADER = "X-Tenant-Id"
ACTOR_MEMBER_HEADER = "X-Member-Id"


def _verify_service_key(provided: str) -> None:
    """Constant-time comparison of the presented key against the config."""
    expected = getattr(settings, "SERVICE_API_KEY", None)
    if not expected:
        # Fail closed: an unconfigured deployment accepts no service calls.
        raise unauthorized("Service authentication is not enabled")
    if not hmac.compare_digest(provided, expected):
        raise unauthorized("Invalid service credentials")


def _parse_uuid(raw: str | None, header: str) -> uuid.UUID | None:
    if not raw:
        return None
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise unauthorized(f"Invalid {header} header")


def _require_member_id(request: Request) -> uuid.UUID:
    """Read the acting member id from the request headers."""
    member_id = _parse_uuid(
        request.headers.get(ACTOR_MEMBER_HEADER), ACTOR_MEMBER_HEADER
    )
    if member_id is None:
        raise unauthorized("Missing acting member header")
    return member_id


def _check_claimed_tenant(
    request: Request,
    tenant_id: uuid.UUID,
) -> None:
    """Reject a call whose claimed tenant does not match the route."""
    claimed_tenant = _parse_uuid(
        request.headers.get(ACTOR_TENANT_HEADER), ACTOR_TENANT_HEADER
    )
    if claimed_tenant is not None and claimed_tenant != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Tenant mismatch"
        )


def _require_tenant_member(
    member: TenantMember | None,
    tenant_id: uuid.UUID,
) -> TenantMember:
    """Return the member, or fail if it does not belong to the tenant."""
    # A member of another tenant is reported as "not found" — the same
    # answer a caller gets for a member that never existed, so the
    # endpoint cannot be used to probe other tenants' member ids.
    if member is None or member.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Member not found"
        )
    if member.archived_at is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Member is archived"
        )
    return member


async def resolve_service_member(
    request: Request,
    db: AsyncSession,
    tenant_id: uuid.UUID,
) -> TenantMember | None:
    """Resolve the acting member for an internal service call.

    Returns ``None`` when the request is not a service call at all (no
    ``X-Service-Key`` header), so the caller can fall back to the JWT
    path. Raises 401 when the credential is missing or wrong, and 404
    when the named member does not exist in this tenant.
    """
    provided_key = request.headers.get(SERVICE_KEY_HEADER)
    if provided_key is None:
        return None

    _verify_service_key(provided_key)

    member_id = _require_member_id(request)
    _check_claimed_tenant(request, tenant_id)

    member = await SQLAlchemyRepository(TenantMember, db).get_by_id(member_id)
    return _require_tenant_member(member, tenant_id)
