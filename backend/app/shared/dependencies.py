import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import verify_token
from app.database import get_db
from app.models import TenantMember, User
from app.shared.repository import SQLAlchemyRepository


@dataclass(frozen=True)
class SessionContext:
    """Resolved caller identity for a bearer token.

    A session is either a real user (``user`` set) or a ghost member
    (``member`` set — no ``users`` row, the member authenticates with a
    PIN). Exactly one of the two is populated.
    """

    user: User | None
    member: TenantMember | None
    payload: dict

    @property
    def is_ghost(self) -> bool:
        return self.user is None and self.member is not None


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def _password_version_from_payload(payload: dict) -> int:
    version = payload.get("password_version")
    return version if isinstance(version, int) else 0


security = HTTPBearer()


async def get_session_context(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SessionContext:
    """Resolve the caller as either a real user or a ghost member.

    Real-user JWT (``sub=user_id``) → ``user`` is set, and the token's
    ``password_version`` must match the live row.

    Ghost JWT (``sub=member_id``, ``tenant_id``, ``member_auth_version``)
    → ``member`` is set. The token's tenant claim must match the member's
    tenant and the member's auth version must still be current.
    """
    from app.services.auth.ghost_login import verify_member_auth_version

    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise _unauthorized("Invalid token")

    sub = payload.get("sub")
    if not sub:
        raise _unauthorized("Invalid token payload")

    try:
        sub_uuid = uuid.UUID(sub)
    except ValueError:
        raise _unauthorized("Invalid token payload")

    user = await SQLAlchemyRepository(User, db).get_by_id(sub_uuid)
    if user is not None:
        if _password_version_from_payload(payload) != user.password_version:
            raise _unauthorized("Invalid token")
        return SessionContext(user=user, member=None, payload=payload)

    member = await SQLAlchemyRepository(TenantMember, db).get_by_id(sub_uuid)
    if member is None:
        raise _unauthorized("Invalid token")

    token_tenant_id = payload.get("tenant_id")
    if token_tenant_id and token_tenant_id != str(member.tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token not valid for this tenant",
        )

    try:
        await verify_member_auth_version(payload, db)
    except Exception:
        raise _unauthorized("Member session invalidated")

    return SessionContext(user=None, member=member, payload=payload)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Extract and validate user from JWT token."""
    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise _unauthorized("Invalid token")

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
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenantMember:
    """Resolve the caller's ``TenantMember`` for *tenant_id* from either a
    real-user JWT or a ghost JWT.

    - Real-user JWT (``sub=user_id``): resolves the User, finds the
      TenantMember row scoped to *tenant_id*.
    - Ghost JWT (``sub=member_id``, ``tenant_id``, ``member_auth_version``,
      ``ghost=True``): resolves the TenantMember directly.

    Verifies:

    - ``tenant_id`` claim matches the path param when present (else 403).
    - ``member_auth_version`` matches the live row (else 401).
    - Real-user JWT's ``password_version`` matches (else 401).
    """
    return await get_member_or_user(tenant_id, credentials, db)


async def get_admin_member(
    member: Annotated[TenantMember, Depends(get_tenant_member)],
) -> TenantMember:
    """Ensure the member has admin or owner roles."""
    if member.role not in ["admin", "owner", "tenant_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin permissions required"
        )
    return member


async def get_member_or_user(
    tenant_id: uuid.UUID,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenantMember:
    """Resolve the caller's TenantMember for *tenant_id* from either a
    real-user JWT or a ghost JWT.

    - Real-user JWT (``sub=user_id``): resolves the User, finds the
      TenantMember row scoped to *tenant_id*.
    - Ghost JWT (``sub=member_id``, ``tenant_id``, ``member_auth_version``,
      ``ghost=True``): resolves the TenantMember directly.

    Verifies:

    - ``tenant_id`` claim matches the path param (else 403).
    - ``member_auth_version`` matches the live row (else 401).
    - Real-user JWT's ``password_version`` matches (else 401).
    """
    from app.services.auth.ghost_login import verify_member_auth_version

    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        )

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload"
        )

    sub_uuid = uuid.UUID(sub)
    user_repo = SQLAlchemyRepository(User, db)
    member_repo = SQLAlchemyRepository(TenantMember, db)

    user = await user_repo.get_by_id(sub_uuid)
    if user is not None:
        # Real-user path — enforce password_version.
        if _password_version_from_payload(payload) != user.password_version:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
            )

    token_tenant_id = payload.get("tenant_id")
    if token_tenant_id and token_tenant_id != str(tenant_id):
        # Real-user tokens may not carry tenant_id (multi-tenant user).
        # Only enforce the claim when present.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token not valid for this tenant",
        )

    if user is not None:
        members = await member_repo.get_all(tenant_id=tenant_id, user_id=user.id)
        if not members:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Not a member of this tenant",
            )
        member = members[0]
    else:
        # Ghost path — sub is the member_id directly.
        member = await member_repo.get_by_id(sub_uuid)
        if member is None or member.tenant_id != tenant_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Not a member of this tenant",
            )

    # Enforce member_auth_version. No-op when the payload has no
    # member_id claim (defensive — pure real-user path).
    try:
        await verify_member_auth_version(payload, db)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Member session invalidated",
        )
    return member
