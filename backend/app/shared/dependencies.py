import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import verify_token
from app.database import get_db
from app.models import TenantMember, User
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
    """Resolve the caller's ``TenantMember`` for *tenant_id* from a
    user JWT.
    """
    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise _unauthorized("Invalid token")

    user_id = payload.get("sub")
    if not user_id:
        raise _unauthorized("Invalid token payload")

    repo = SQLAlchemyRepository(TenantMember, db)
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


async def get_admin_member(
    member: Annotated[TenantMember, Depends(get_tenant_member)],
) -> TenantMember:
    """Ensure the member has admin or owner roles."""
    if member.role not in ["admin", "owner", "tenant_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Admin permissions required"
        )
    return member
