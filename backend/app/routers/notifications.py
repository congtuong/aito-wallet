import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.notification import NotificationResponse
from app.services.notifications.in_app import InAppChannel
from app.services.notifications.service import NotificationService
from app.schemas.pagination import PaginationParams, PaginatedResponse
from typing import Annotated

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


class NotificationCreate(BaseModel):
    member_id: uuid.UUID
    type: str
    title: str
    message: str | None = None


class MarkReadResponse(BaseModel):
    success: bool
    count: int = 0


@router.post("/{tenant_id}", response_model=NotificationResponse)
async def create_notification(
    tenant_id: uuid.UUID,
    data: NotificationCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new notification."""
    channel = InAppChannel(db)
    service = NotificationService(channel)
    return await service.create(
        tenant_id=tenant_id,
        member_id=data.member_id,
        type=data.type,
        title=data.title,
        message=data.message,
    )


@router.get("/{tenant_id}", response_model=PaginatedResponse[NotificationResponse])
async def list_unread_notifications(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    params: Annotated[PaginationParams, Depends()],
    unread_only: bool = False,
    db: AsyncSession = Depends(get_db),
):
    """List notifications for a member."""
    channel = InAppChannel(db)
    service = NotificationService(channel)
    items, total = await service.list_notifications(
        tenant_id,
        member_id,
        unread_only=unread_only,
        page=params.page,
        page_size=params.page_size,
    )
    return PaginatedResponse.create(
        items=[NotificationResponse.model_validate(n) for n in items],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.patch("/{tenant_id}/{notification_id}/read", response_model=MarkReadResponse)
async def mark_notification_read(
    tenant_id: uuid.UUID,
    notification_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Mark a notification as read."""
    channel = InAppChannel(db)
    service = NotificationService(channel)
    success = await service.mark_read(notification_id)
    return MarkReadResponse(success=success)


@router.post("/{tenant_id}/read-all", response_model=MarkReadResponse)
async def mark_all_read(
    tenant_id: uuid.UUID,
    member_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Mark all notifications as read for a member."""
    channel = InAppChannel(db)
    service = NotificationService(channel)
    count = await service.mark_all_read(tenant_id, member_id)
    return MarkReadResponse(success=True, count=count)
