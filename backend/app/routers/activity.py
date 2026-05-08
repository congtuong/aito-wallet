import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.activity_log import ActivityLog
from app.schemas.pagination import PaginationParams, PaginatedResponse
from app.shared.dependencies import get_tenant_member
from app.models.tenant_member import TenantMember
from typing import Annotated
from sqlalchemy import func

router = APIRouter(prefix="/api/activity", tags=["activity"])


class ActivityResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    member_id: uuid.UUID
    action: str
    entity_type: str
    entity_id: uuid.UUID
    changes: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


@router.get("/{tenant_id}", response_model=PaginatedResponse[ActivityResponse])
async def list_activity(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    params: Annotated[PaginationParams, Depends()],
    member_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    """
    List activity logs for a tenant.

    Optionally filter by member_id.
    """
    stmt = select(ActivityLog).where(ActivityLog.tenant_id == tenant_id)

    if member_id:
        stmt = stmt.where(ActivityLog.member_id == member_id)

    stmt = stmt.order_by(ActivityLog.created_at.desc())

    # Count total
    count_stmt = select(func.count()).select_from(stmt.subquery())
    count_result = await db.execute(count_stmt)
    total = count_result.scalar() or 0

    # Get items
    stmt = stmt.offset((params.page - 1) * params.page_size).limit(params.page_size)
    result = await db.execute(stmt)
    items = list(result.scalars().all())

    return PaginatedResponse.create(
        items=[ActivityResponse.model_validate(i) for i in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )
