import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.activity_log import ActivityLog
from app.schemas.pagination import PaginationParams, PaginatedResponse
from app.shared.dependencies import get_admin_member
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
    _admin: Annotated[TenantMember, Depends(get_admin_member)],
    params: Annotated[PaginationParams, Depends()],
    event: str | None = Query(default=None, alias="event"),
    actor: uuid.UUID | None = Query(default=None, alias="actor"),
    date_from: datetime | None = Query(default=None, alias="from"),
    date_to: datetime | None = Query(default=None, alias="to"),
    db: AsyncSession = Depends(get_db),
):
    """
    List activity logs for a tenant (Phase 09 admin feed).

    Optional filters:
    - event: exact match on ``action`` (e.g. ``pin.changed``)
    - actor: filter by actor member id
    - from / to: ISO datetime range on ``created_at``
    """
    stmt = select(ActivityLog).where(ActivityLog.tenant_id == tenant_id)

    if event:
        stmt = stmt.where(ActivityLog.action == event)
    if actor:
        stmt = stmt.where(ActivityLog.member_id == actor)
    if date_from is not None:
        stmt = stmt.where(ActivityLog.created_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(ActivityLog.created_at <= date_to)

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
