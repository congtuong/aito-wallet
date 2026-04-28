import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt import verify_token
from app.database import get_db
from app.models import TenantMember, User
from app.shared.repository import SQLAlchemyRepository

security = HTTPBearer()


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """Extract and validate user from JWT token."""
    try:
        payload = verify_token(credentials.credentials)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        )

    if payload.get("role") == "ghost":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ghost tokens cannot access user-level APIs",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload"
        )

    repo = SQLAlchemyRepository(User, db)
    user = await repo.get_by_id(uuid.UUID(user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found"
        )
    return user


async def get_tenant_member(
    tenant_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> TenantMember:
    """Get the tenant member record for the current user or ghost user."""
    try:
        payload = verify_token(credentials.credentials)
        print(f"DEBUG: Token verified. Payload: {payload}")
    except Exception as e:
        print(f"DEBUG: Token verification failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid token: {str(e)}"
        )

    role = payload.get("role")
    member_id = payload.get("member_id")
    user_id = payload.get("sub")

    repo = SQLAlchemyRepository(TenantMember, db)

    if role == "ghost" and member_id:
        print(f"DEBUG: Handling ghost member: {member_id}")
        member = await repo.get_by_id(uuid.UUID(member_id))
        if not member:
            print(f"DEBUG: Ghost member not found: {member_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Invalid ghost session"
            )
        if str(member.tenant_id) != str(tenant_id):
            print(
                f"DEBUG: Tenant mismatch for ghost: {member.tenant_id} != {tenant_id}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Invalid ghost session"
            )
        return member

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload"
        )

    # For regular users, find their member record in this tenant
    members = await repo.get_all(tenant_id=tenant_id, user_id=uuid.UUID(user_id))

    if not members:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this tenant"
        )

    return members[0]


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
