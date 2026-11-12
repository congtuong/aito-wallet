"""JWT authentication and authorization utilities."""
import uuid

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_agents.config import settings
from courtpay_agents.database import get_db

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Verify JWT and return user payload.

    Mirrors the backend's account-session rules: a PIN ("ghost") session is
    member-scoped and must not act as the account, and a token whose
    ``password_version`` is behind the live row is stale (the password was
    changed after it was minted).

    Args:
        credentials: HTTP Bearer credentials from Authorization header
        db: Session used for the version check

    Returns:
        Dict with user_id key

    Raises:
        HTTPException: 401 if token is missing, invalid, expired, or scoped
    """
    if not credentials:
        raise HTTPException(status_code=401, detail="Missing token")

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET,
            algorithms=["HS256"],
        )
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=401, detail="Invalid token") from e

    if payload.get("ghost"):
        raise HTTPException(
            status_code=401, detail="Member session is not an account session"
        )

    raw_user_id = payload.get("sub")
    if not raw_user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    try:
        user_id = uuid.UUID(str(raw_user_id))
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    row = (
        await db.execute(
            text("SELECT password_version FROM users WHERE id = :uid"),
            {"uid": str(user_id)},
        )
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    claimed_version = payload.get("password_version", 0)
    if (row[0] or 0) != (claimed_version if isinstance(claimed_version, int) else 0):
        raise HTTPException(status_code=401, detail="Invalid token")

    return {"user_id": str(user_id)}


async def verify_tenant_member(
    tenant_id: str,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Verify user is a member of the given tenant.

    Args:
        tenant_id: Tenant UUID string
        user: User dict from get_current_user
        db: Database session

    Returns:
        Dict with user_id, tenant_id, member_id, member_name

    Raises:
        HTTPException: 403 if user is not a member of the tenant
    """
    user_id = user["user_id"]
    tenant_uuid = uuid.UUID(tenant_id)

    # Query tenant_members table directly using raw SQL
    result = await db.execute(
        text(
            "SELECT id, tenant_id, user_id, name, role FROM tenant_members "
            "WHERE tenant_id = :tid AND user_id = :uid "
            "AND archived_at IS NULL"
        ),
        {"tid": str(tenant_uuid), "uid": str(user_id)},
    )

    row = result.fetchone()

    if not row:
        raise HTTPException(status_code=403, detail="Not a member of this tenant")

    return {
        "user_id": user_id,
        "tenant_id": tenant_uuid,
        "member_id": row[0] if isinstance(row[0], uuid.UUID) else uuid.UUID(str(row[0])),
        "member_name": row[3],
    }
