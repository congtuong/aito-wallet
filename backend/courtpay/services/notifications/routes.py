"""Notification read-side endpoints.

Phase 04 cleanup: writes go through ``NotificationOutbox.enqueue`` (in
domain services); reads go through ``NotificationService`` which owns
the SQL via the shared ``SQLAlchemyRepository``. The router no longer
touches ``db.execute`` directly.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi import status as http_status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.schemas.notification import NotificationResponse
from courtpay.schemas.pagination import PaginationParams, PaginatedResponse
from courtpay.services.notifications.actions import store as action_store
from courtpay.services.notifications.outbox import NotificationOutbox
from courtpay.services.notifications.service import NotificationService
from courtpay.shared.dependencies import (
    get_admin_member,
    get_current_user,
    get_tenant_member,
)


router = APIRouter(prefix="/api/notifications", tags=["notifications"])


class NotificationCreate(BaseModel):
    member_id: uuid.UUID
    type: str
    title: str
    message: str | None = None


class MarkReadResponse(BaseModel):
    success: bool
    count: int = 0


def _service(
    db: AsyncSession = Depends(get_db, scope="function"),
) -> NotificationService:
    return NotificationService(db)


@router.get("/me", response_model=PaginatedResponse[NotificationResponse])
async def list_global_notifications(
    params: Annotated[PaginationParams, Depends()],
    current_user: Annotated[User, Depends(get_current_user)],
    unread_only: bool = False,
    service: NotificationService = Depends(_service),
):
    """List notifications for the current user across all tenants."""
    rows, total = await service.list_for_user(
        current_user.id,
        unread_only=unread_only,
        page=params.page,
        page_size=params.page_size,
    )
    items: list[NotificationResponse] = []
    visible = await action_store.visible_metadata(
        service.session, [notification for notification, _ in rows]
    )
    for notification, tenant_name in rows:
        notification.tenant_name = tenant_name
        items.append(
            NotificationResponse.model_validate(notification).model_copy(
                update={
                    "notif_metadata": visible.get(
                        notification.id, notification.notif_metadata
                    )
                }
            )
        )
    return PaginatedResponse.create(
        items=items, total=total, page=params.page, page_size=params.page_size
    )


@router.patch("/me/{notification_id}/read", response_model=MarkReadResponse)
async def mark_global_notification_read(
    notification_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    service: NotificationService = Depends(_service),
):
    """Mark a notification as read (global, user-scoped)."""
    success = await service.mark_read_for_user(current_user.id, notification_id)
    return MarkReadResponse(success=success)


@router.post("/me/read-all", response_model=MarkReadResponse)
async def mark_all_global_read(
    current_user: Annotated[User, Depends(get_current_user)],
    service: NotificationService = Depends(_service),
):
    """Mark all notifications as read for the current user across all tenants."""
    count = await service.mark_all_read_for_user(current_user.id)
    return MarkReadResponse(success=True, count=count)


@router.post("/{tenant_id}", response_model=NotificationResponse)
async def create_notification(
    tenant_id: uuid.UUID,
    data: NotificationCreate,
    admin: Annotated[TenantMember, Depends(get_admin_member)],
    db: AsyncSession = Depends(get_db, scope="function"),
):
    """Enqueue a new notification via the outbox."""
    recipient = await db.get(TenantMember, data.member_id)
    if recipient is None or recipient.tenant_id != tenant_id:
        # The caller administers *this* tenant; naming a member of another
        # tenant would inject a message into someone else's inbox.
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND, detail="Member not found"
        )
    notification = await NotificationOutbox(db).enqueue(
        tenant_id=tenant_id,
        member_id=data.member_id,
        type=data.type,
        title=data.title,
        message=data.message,
        notif_metadata=None,
        channels=("in_app", "telegram", "email"),
    )
    return NotificationResponse.model_validate(notification)


@router.get("/{tenant_id}", response_model=PaginatedResponse[NotificationResponse])
async def list_unread_notifications(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    params: Annotated[PaginationParams, Depends()],
    unread_only: bool = False,
    type: str | None = None,
    service: NotificationService = Depends(_service),
):
    """List notifications for the current member."""
    notifications, total = await service.list_for_member(
        current_member.id,
        tenant_id,
        unread_only=unread_only,
        page=params.page,
        page_size=params.page_size,
        notification_type=type,
    )
    visible = await action_store.visible_metadata(service.session, notifications)
    return PaginatedResponse.create(
        items=[
            NotificationResponse.model_validate(notification).model_copy(
                update={
                    "notif_metadata": visible.get(
                        notification.id, notification.notif_metadata
                    )
                }
            )
            for notification in notifications
        ],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.patch("/{tenant_id}/{notification_id}/read", response_model=MarkReadResponse)
async def mark_notification_read(
    tenant_id: uuid.UUID,
    notification_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    service: NotificationService = Depends(_service),
):
    """Mark a notification as read."""
    success = await service.mark_read_for_member(current_member.id, notification_id)
    return MarkReadResponse(success=success)


@router.post("/{tenant_id}/read-all", response_model=MarkReadResponse)
async def mark_all_read(
    tenant_id: uuid.UUID,
    current_member: Annotated[TenantMember, Depends(get_tenant_member)],
    service: NotificationService = Depends(_service),
):
    """Mark all notifications as read for the current member."""
    count = await service.mark_all_read_for_member(tenant_id, current_member.id)
    return MarkReadResponse(success=True, count=count)
