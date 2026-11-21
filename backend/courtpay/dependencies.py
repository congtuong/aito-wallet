"""FastAPI dependencies that aren't tied to a single router.

``requires_verified_email`` is the email-verification gate for write
endpoints (tenant create / join, event post / vote). Mount it on any
router that mutates tenant state.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials

from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.shared.dependencies import get_current_user, optional_security
from courtpay.shared.http_errors import not_authenticated
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.service_auth import resolve_service_member
from sqlalchemy.ext.asyncio import AsyncSession


async def requires_verified_email(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Reject unverified callers with a stable discriminator.

    ``current_user`` already resolves the JWT → User. We just check the
    verification flag and raise 403 ``email_not_verified`` if missing.
    """
    if current_user.email_verified_at is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="email_not_verified",
        )
    return current_user


async def get_verified_tenant_member(
    tenant_id: uuid.UUID,
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(optional_security)
    ],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> TenantMember:
    """Verified-email + tenant-membership combined dep.

    Two ways in, checked in this order:

    1. **Service auth** — an internal caller (the MCP server) presents
       ``X-Service-Key`` and names the acting member, who is re-read
       from this service's own database. The email gate does not apply:
       it exists to stop a *self-registered, unverified account* from
       writing to tenant state, and an internal caller is re-authenticated
       and its member claim re-validated. This keeps the agent path's
       authorization the same as it was before MCP became an HTTP client.
    2. **JWT** — a real user with a verified email who is a member of
       this tenant. Unchanged.

    The JWT branch resolves the user itself rather than through
    ``Depends(requires_verified_email)`` because a dependency's
    sub-dependencies are resolved *before* its body runs: the email gate
    would then fire on the service path too, before the service member
    could be considered.
    """
    member = await resolve_service_member(request, db, tenant_id)
    if member is not None:
        return member

    if credentials is None:
        raise not_authenticated()
    current_user = await get_current_user(credentials, db)
    if current_user.email_verified_at is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="email_not_verified",
        )

    repo = SQLAlchemyRepository(TenantMember, db)
    members = await repo.get_all(
        tenant_id=tenant_id, user_id=current_user.id, archived_at=None
    )
    if not members:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this tenant"
        )
    return members[0]
