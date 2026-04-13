import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.activity_log import ActivityLog

router = APIRouter(prefix="/activity", tags=["activity"])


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


@router.get("/{tenant_id}", response_model=list[ActivityResponse])
async def list_activity(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID | None = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    """
    List activity logs for a tenant.

    Optionally filter by member_id.
    """
    stmt = select(ActivityLog).where(ActivityLog.tenant_id == tenant_id)

    if member_id:
        stmt = stmt.where(ActivityLog.member_id == member_id)

    stmt = stmt.order_by(ActivityLog.created_at.desc()).limit(limit)

    result = await db.execute(stmt)
    return list(result.scalars().all())
