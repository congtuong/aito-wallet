import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import verify_token
from app.database import get_db
from app.models import TenantMember, Tenant, User
from app.models.event import Event
from app.shared.repository import SQLAlchemyRepository


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def _password_version_from_payload(payload: dict) -> int:
    version = payload.get("password_version")
    return version if isinstance(version, int) else 0


security = HTTPBearer()


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Extract and validate user from JWT token."""
    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise _unauthorized("Invalid token")

    if payload.get("role") == "ghost":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ghost tokens cannot access user-level APIs",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise _unauthorized("Invalid token payload")

    repo = SQLAlchemyRepository(User, db)
    user = await repo.get_by_id(uuid.UUID(user_id))
    if user is None:
        raise _unauthorized("User not found")
    if _password_version_from_payload(payload) != user.password_version:
        raise _unauthorized("Invalid token")
    return user


async def get_tenant_member(
    tenant_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> TenantMember:
    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise _unauthorized("Invalid token")

    role = payload.get("role")
    member_id = payload.get("member_id")
    user_id = payload.get("sub")

    repo = SQLAlchemyRepository(TenantMember, db)

    if role == "ghost" and member_id:
        member = await repo.get_by_id(uuid.UUID(member_id))
        if not member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Invalid ghost session"
            )
        if str(member.tenant_id) != str(tenant_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Invalid ghost session"
            )
        return member

    if not user_id:
        raise _unauthorized("Invalid token payload")

    user_repo = SQLAlchemyRepository(User, db)
    user = await user_repo.get_by_id(uuid.UUID(user_id))
    if user is None:
        raise _unauthorized("User not found")
    if _password_version_from_payload(payload) != user.password_version:
        raise _unauthorized("Invalid token")

    members = await repo.get_all(tenant_id=tenant_id, user_id=user.id)
    if not members:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this tenant"
        )

    return members[0]


async def get_tenant_member_from_token(
    event_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> TenantMember:
    """Resolve the tenant member from a JWT for ghost event endpoints. Accepts
    both PIN-minted ghost tokens (member_id + role=ghost) and regular admin
    tokens (sub=user_id) — admins previewing a share link get the same view
    without needing to mint a ghost session first.

    `event_id` comes from the URL path so the tenant can be looked up before
    resolving the member (admin tokens don't carry tenant_id).
    """
    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise _unauthorized("Invalid token")

    event = await db.get(Event, event_id)
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )
    tenant_id = event.tenant_id

    role = payload.get("role")
    member_id = payload.get("member_id")
    user_id = payload.get("sub")

    repo = SQLAlchemyRepository(TenantMember, db)

    if role == "ghost" and member_id:
        member = await repo.get_by_id(uuid.UUID(member_id))
        # Tenant scope is enforced by the caller (router) so the share-token
        # gate can return 401 vs cross-tenant 404 distinctly.
        if not member:
            raise _unauthorized("Invalid ghost session")
        return member

    if user_id:
        user_repo = SQLAlchemyRepository(User, db)
        user = await user_repo.get_by_id(uuid.UUID(user_id))
        if not user:
            raise _unauthorized("Invalid token")
        if _password_version_from_payload(payload) != user.password_version:
            raise _unauthorized("Invalid token")
        members = await repo.get_all(tenant_id=tenant_id, user_id=user.id)
        if not members:
            raise _unauthorized("Invalid token")
        return members[0]

    raise _unauthorized("Invalid token")


async def verify_share_token(
    share_token: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Tenant:
    """Validate the per-tenant share_token UUID. Used by all public-by-URL
    surfaces (iCal feed, ghost portal, QR join) so a single rotation
    invalidates them all. Returns the loaded Tenant row for downstream use.

    `share_token` is globally unique (`Tenant.share_token` has a unique
    index), so a single lookup by `share_token` is sufficient — no need to
    also require `tenant_id` as a query param. Previously the dep took both,
    which forced endpoints without a path-level `tenant_id` (`/verify`,
    `/set-pin`) to expose an extra `?tenant_id=` query parameter that the
    frontend had to remember to send. Dropped here so every public-by-URL
    surface is keyed by `share_token` alone.
    """
    tenant = (
        await db.execute(select(Tenant).where(Tenant.share_token == share_token))
    ).scalar_one_or_none()
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing share token",
        )
    return tenant


async def get_admin_member(
    member: Annotated[TenantMember, Depends(get_tenant_member)],
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> TenantMember:
    """Ensure the member has admin or owner roles. Ghost tokens are never allowed admin access."""
    # Double check the token payload to ensure it's not a ghost token
    try:
        payload = verify_token(credentials.credentials)
        if payload.get("role") == "ghost":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Ghost tokens cannot have admin access",
            )
    except Exception:
        # If token fails here, get_tenant_member would have already failed,
        # but we catch just in case.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        )

    if member.role not in ["admin", "owner", "tenant_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin permissions required"
        )
    return member
