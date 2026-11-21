import uuid
from dataclasses import dataclass
from typing import Annotated, Awaitable, Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.shared.roles import is_staff
from courtpay.auth.jwt import password_version_from_payload, verify_token
from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.shared.http_errors import not_authenticated, unauthorized
from courtpay.shared.repository import SQLAlchemyRepository
from courtpay.shared.service_auth import resolve_service_member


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


security = HTTPBearer()
# Optional bearer for the member-scoped dependency: the service-auth path
# (see ``app.shared.service_auth``) authenticates without a user JWT, so
# the bearer has to be allowed to be absent here. The "no credentials at
# all" case is answered with the same 401 the bearer scheme would raise.
optional_security = HTTPBearer(auto_error=False)


def _verified_token_payload(
    credentials: HTTPAuthorizationCredentials,
) -> dict:
    """Decode the bearer token, rejecting anything that does not verify."""
    try:
        return verify_token(credentials.credentials)
    except Exception:
        raise unauthorized("Invalid token")


def _session_subject_uuid(payload: dict) -> uuid.UUID:
    """Read the ``sub`` claim of a session token as a UUID."""
    sub = payload.get("sub")
    if not sub:
        raise unauthorized("Invalid token payload")
    try:
        return uuid.UUID(sub)
    except ValueError:
        raise unauthorized("Invalid token payload")


def _assert_password_version(payload: dict, user: User) -> None:
    """Reject a token whose ``password_version`` is behind the live row."""
    if password_version_from_payload(payload) != user.password_version:
        raise unauthorized("Invalid token")


def _assert_member_token_tenant(payload: dict, member: TenantMember) -> None:
    """Reject a token whose ``tenant_id`` claim differs from the member's."""
    token_tenant_id = payload.get("tenant_id")
    if token_tenant_id and token_tenant_id != str(member.tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token not valid for this tenant",
        )


async def _enforce_member_auth_version(
    verify_member_auth_version: Callable[[dict, AsyncSession], Awaitable[None]],
    payload: dict,
    db: AsyncSession,
) -> None:
    """Reject a token whose ``member_auth_version`` is behind the live row."""
    try:
        await verify_member_auth_version(payload, db)
    except Exception:
        raise unauthorized("Member session invalidated")


async def get_session_context(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> SessionContext:
    """Resolve the caller as either a real user or a ghost member.

    Real-user JWT (``sub=user_id``) → ``user`` is set, and the token's
    ``password_version`` must match the live row.

    Ghost JWT (``sub=member_id``, ``tenant_id``, ``member_auth_version``)
    → ``member`` is set. The token's tenant claim must match the member's
    tenant and the member's auth version must still be current.

    A linked member who signed in with their group PIN also carries
    ``ghost=True`` with ``sub=user_id``; they are resolved as a *member*
    session, never as the account, so a shared six-digit PIN cannot reach
    account-wide surfaces.
    """
    from courtpay.services.auth.ghost_login import verify_member_auth_version

    payload = _verified_token_payload(credentials)
    sub_uuid = _session_subject_uuid(payload)

    if payload.get("ghost"):
        member = await _ghost_session_member(payload, sub_uuid, db)
        await _enforce_member_auth_version(verify_member_auth_version, payload, db)
        return SessionContext(user=None, member=member, payload=payload)

    user = await SQLAlchemyRepository(User, db).get_by_id(sub_uuid)
    if user is not None:
        _assert_password_version(payload, user)
        return SessionContext(user=user, member=None, payload=payload)

    member = await SQLAlchemyRepository(TenantMember, db).get_by_id(sub_uuid)
    if member is None:
        raise unauthorized("Invalid token")
    if member.archived_at is not None:
        raise unauthorized("Member is no longer active")

    _assert_member_token_tenant(payload, member)
    await _enforce_member_auth_version(verify_member_auth_version, payload, db)

    return SessionContext(user=None, member=member, payload=payload)


async def _ghost_session_member(
    payload: dict,
    sub_uuid: uuid.UUID,
    db: AsyncSession,
) -> TenantMember:
    """The member a ``ghost`` token acts as, checked against the live row.

    ``member_id`` is authoritative when present: linked members carry
    ``sub=user_id`` (so the account keeps its identity) while the PIN
    session itself is scoped to one membership.
    """
    raw_member_id = payload.get("member_id")
    member_uuid = sub_uuid
    if raw_member_id:
        try:
            member_uuid = uuid.UUID(str(raw_member_id))
        except ValueError:
            raise unauthorized("Invalid token payload")

    member = await SQLAlchemyRepository(TenantMember, db).get_by_id(member_uuid)
    if member is None:
        raise unauthorized("Invalid token")
    if member.archived_at is not None:
        raise unauthorized("Member is no longer active")

    _assert_member_token_tenant(payload, member)
    return member


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> User:
    """Extract and validate user from JWT token."""
    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise unauthorized("Invalid token")

    if payload.get("ghost"):
        # A group PIN (or a linked member's PIN) proves one membership,
        # never the account itself. Account-wide routes must use the
        # password/OAuth session.
        raise unauthorized("Member session is not an account session")

    user_id = payload.get("sub")
    if not user_id:
        raise unauthorized("Invalid token payload")

    repo = SQLAlchemyRepository(User, db)
    user = await repo.get_by_id(uuid.UUID(user_id))
    if user is None:
        raise unauthorized("User not found")
    if password_version_from_payload(payload) != user.password_version:
        raise unauthorized("Invalid token")
    return user


async def get_tenant_member(
    tenant_id: uuid.UUID,
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(optional_security)
    ],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> TenantMember:
    """Resolve the caller's ``TenantMember`` for *tenant_id*.

    Two ways in, checked in this order:

    1. **Service auth** — an internal caller (the MCP server) presents
       ``X-Service-Key`` plus the acting member. The member is re-read
       from this service's own database, so the claim is checked, not
       trusted. See ``app.shared.service_auth``.
    2. **JWT** — a real-user or ghost bearer token.

    Verifies:

    - ``tenant_id`` claim matches the path param when present (else 403).
    - ``member_auth_version`` matches the live row (else 401).
    - Real-user JWT's ``password_version`` matches (else 401).
    """
    member = await resolve_service_member(request, db, tenant_id)
    if member is not None:
        return member

    if credentials is None:
        raise not_authenticated()
    return await get_member_or_user(tenant_id, credentials, db)


async def get_admin_member(
    member: Annotated[TenantMember, Depends(get_tenant_member)],
) -> TenantMember:
    """Ensure the member has admin or owner roles."""
    if not is_staff(member.role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin permissions required"
        )
    return member


async def _resolve_member_for_user(
    member_repo: SQLAlchemyRepository,
    tenant_id: uuid.UUID,
    user: User,
) -> TenantMember:
    """Find the caller's active member row in *tenant_id* from their user row.

    Archived rows are excluded: removing a member has to end their access,
    not just hide them from the roster.
    """
    members = await member_repo.get_all(
        tenant_id=tenant_id, user_id=user.id, archived_at=None
    )
    if not members:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not a member of this tenant",
        )
    return members[0]


async def _resolve_member_for_ghost(
    member_repo: SQLAlchemyRepository,
    tenant_id: uuid.UUID,
    sub_uuid: uuid.UUID,
) -> TenantMember:
    """Resolve the ghost path: ``sub`` is the member id directly."""
    member = await member_repo.get_by_id(sub_uuid)
    if member is None or member.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not a member of this tenant",
        )
    if member.archived_at is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Member is no longer active",
        )
    return member


def _decode_token_payload(
    credentials: HTTPAuthorizationCredentials,
) -> dict:
    """Verify the bearer token and return its payload.

    Raises 401 when the token does not verify or carries no ``sub``.
    """
    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        )

    if not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload"
        )
    return payload


def _assert_subject_tenant(payload: dict, tenant_id: uuid.UUID) -> None:
    """Reject a subject token whose ``tenant_id`` claim points elsewhere.

    Real-user tokens may not carry ``tenant_id`` at all (a multi-tenant
    user), so the claim is only enforced when it is present.
    """
    token_tenant_id = payload.get("tenant_id")
    if token_tenant_id and token_tenant_id != str(tenant_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token not valid for this tenant",
        )


async def _resolve_subject_member(
    payload: dict,
    tenant_id: uuid.UUID,
    user_repo: SQLAlchemyRepository,
    member_repo: SQLAlchemyRepository,
) -> TenantMember:
    """Resolve the caller's member row from the token's subject.

    A real-user token names a user; the member row is then looked up in
    *tenant_id*. A ghost token names the member directly.
    """
    sub_uuid = uuid.UUID(payload["sub"])
    user = await user_repo.get_by_id(sub_uuid)
    if user is not None:
        # Real-user path — enforce password_version.
        if password_version_from_payload(payload) != user.password_version:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
            )

    _assert_subject_tenant(payload, tenant_id)

    if user is not None:
        return await _resolve_member_for_user(member_repo, tenant_id, user)
    # Ghost path — sub is the member_id directly.
    return await _resolve_member_for_ghost(member_repo, tenant_id, sub_uuid)


async def get_member_or_user(
    tenant_id: uuid.UUID,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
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
    from courtpay.services.auth.ghost_login import verify_member_auth_version

    payload = _decode_token_payload(credentials)
    user_repo = SQLAlchemyRepository(User, db)
    member_repo = SQLAlchemyRepository(TenantMember, db)

    member = await _resolve_subject_member(payload, tenant_id, user_repo, member_repo)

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
