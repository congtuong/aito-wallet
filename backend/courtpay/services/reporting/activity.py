import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.models.activity_log import ActivityLog
from courtpay.schemas.pagination import PaginationParams, PaginatedResponse
from courtpay.shared.dependencies import get_admin_member
from courtpay.models.tenant_member import TenantMember
from typing import Annotated
from sqlalchemy import func

router = APIRouter(prefix="/api/activity", tags=["activity"])


class ActivityResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    member_id: uuid.UUID
    #: The actor's display name. An audit trail that names only a UUID is not
    #: an audit trail; the frontend stores no member list for this feed.
    member_name: str | None = None
    action: str
    entity_type: str
    entity_id: uuid.UUID
    changes: dict | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


def _apply_activity_filters(
    stmt: Select,
    *,
    event: str | None,
    actor: uuid.UUID | None,
    entity_type: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
) -> Select:
    """Narrow the activity-log query with the optional admin filters."""
    if event:
        stmt = stmt.where(ActivityLog.action == event)
    if entity_type:
        stmt = stmt.where(ActivityLog.entity_type == entity_type)
    if actor:
        stmt = stmt.where(ActivityLog.member_id == actor)
    if date_from is not None:
        stmt = stmt.where(ActivityLog.created_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(ActivityLog.created_at <= date_to)
    return stmt


async def _count_activity(db: AsyncSession, stmt: Select) -> int:
    """Count the rows matched by the filtered query."""
    count_stmt = select(func.count()).select_from(stmt.subquery())
    count_result = await db.execute(count_stmt)
    total = count_result.scalar() or 0
    return total


async def _fetch_activity_items(
    db: AsyncSession, stmt: Select, params: PaginationParams
) -> list[tuple[ActivityLog, str | None]]:
    """Fetch one page of activity rows, paired with the actor's name."""
    stmt = stmt.offset((params.page - 1) * params.page_size).limit(params.page_size)
    result = await db.execute(stmt)
    return [(row[0], row[1]) for row in result.all()]


@router.get("/{tenant_id}", response_model=PaginatedResponse[ActivityResponse])
async def list_activity(
    tenant_id: uuid.UUID,
    _admin: Annotated[TenantMember, Depends(get_admin_member)],
    params: Annotated[PaginationParams, Depends()],
    event: str | None = Query(default=None, alias="event"),
    actor: uuid.UUID | None = Query(default=None, alias="actor"),
    entity_type: str | None = Query(default=None, alias="entity_type"),
    date_from: datetime | None = Query(default=None, alias="from"),
    date_to: datetime | None = Query(default=None, alias="to"),
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """
    List activity logs for a tenant (Phase 09 admin feed).

    Optional filters:
    - event: exact match on ``action`` (e.g. ``pin.changed``)
    - actor: filter by actor member id
    - from / to: ISO datetime range on ``created_at``
    """
    stmt = (
        select(ActivityLog, TenantMember.name)
        .outerjoin(TenantMember, TenantMember.id == ActivityLog.member_id)
        .where(ActivityLog.tenant_id == tenant_id)
    )
    stmt = _apply_activity_filters(
        stmt,
        event=event,
        actor=actor,
        entity_type=entity_type,
        date_from=date_from,
        date_to=date_to,
    )

    # ``created_at`` is the *transaction* timestamp, so every row written
    # in one transaction carries the same value. Without a tie-break the
    # order of those rows is arbitrary, and offset pagination over an
    # arbitrary order can show a row twice or skip it entirely. The
    # primary key breaks the tie deterministically.
    stmt = stmt.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())

    # Count total
    total = await _count_activity(db, stmt)

    # Get items
    items = await _fetch_activity_items(db, stmt, params)

    responses: list[ActivityResponse] = []
    for log, actor_name in items:
        response = ActivityResponse.model_validate(log)
        response.member_name = actor_name
        responses.append(response)

    return PaginatedResponse.create(
        items=responses,
        total=total,
        page=params.page,
        page_size=params.page_size,
    )
