"""FastAPI dependencies that aren't tied to a single router.

``requires_verified_email`` is the email-verification gate for write
endpoints (tenant create / join, event post / vote). Mount it on any
router that mutates tenant state.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.database import get_db
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.shared.dependencies import get_current_user
from app.shared.repository import SQLAlchemyRepository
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
    current_user: Annotated[User, Depends(requires_verified_email)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenantMember:
    """Verified-email + tenant-membership combined dep.

    Resolves the caller's ``TenantMember`` for ``tenant_id`` after the
    email-verification gate passes. Replaces ``get_tenant_member`` for
    event write-paths that need both checks.
    """
    repo = SQLAlchemyRepository(TenantMember, db)
    members = await repo.get_all(tenant_id=tenant_id, user_id=current_user.id)
    if not members:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this tenant"
        )
    return members[0]
