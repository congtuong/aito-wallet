"""The public endpoints behind the buttons in an email or Telegram message.

GET only reads (email clients prefetch links, so it must never mutate); POST
performs the decision. Both take the token in the path; the token is an HMAC
over its row, never a stored secret.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.database import get_db
from courtpay.middleware.register_rate_limit import limiter
from courtpay.models.notification import Notification
from courtpay.models.notification_action_token import NotificationActionToken
from courtpay.models.tenant_member import TenantMember
from courtpay.services.notifications.actions import executor, store
from courtpay.services.notifications.actions.executor import ActionInvalid
from courtpay.shared.client_ip import resolve_client_ip
from courtpay.shared.time import now_naive_utc

router = APIRouter(prefix="/api/notifications/actions", tags=["actions"])

# The links are guess-resistant (256-bit HMAC), so this is abuse control only.
_IP_LIMIT = 60
_IP_WINDOW_SECONDS = 60

_STATUS = {
    "action_token_invalid": status.HTTP_404_NOT_FOUND,
    "action_token_expired": status.HTTP_410_GONE,
    "action_already_used": status.HTTP_409_CONFLICT,
    "action_superseded": status.HTTP_410_GONE,
    "action_actor_invalid": status.HTTP_403_FORBIDDEN,
    "action_target_closed": status.HTTP_409_CONFLICT,
}


def _raise(code: str, message: str) -> None:
    raise HTTPException(status_code=_STATUS.get(code, 400), detail=code)


def _throttle(request: Request) -> None:
    ip = resolve_client_ip(request)
    if not limiter.check("action_token_ip", ip, _IP_LIMIT, _IP_WINDOW_SECONDS):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="rate_limited",
            headers={"Retry-After": str(_IP_WINDOW_SECONDS)},
        )


async def _resolve_live(session, token: str) -> NotificationActionToken:
    row = await store.resolve(session, token)
    if row is None:
        _raise("action_token_invalid", "Unknown action link")
    if row.revoked_at is not None:
        _raise("action_already_used", "This action is no longer available")
    if row.used_at is not None:
        _raise("action_already_used", "This action was already handled")
    if row.expires_at < now_naive_utc():
        _raise("action_token_expired", "This action link has expired")
    return row


def _notification_fields(notification: Notification | None) -> dict:
    if notification is None:
        return {"title": "", "message": "", "depositor_name": None}
    return {
        "title": notification.title,
        "message": notification.message or "",
        "depositor_name": (notification.notif_metadata or {}).get("depositor_name"),
    }


async def _notification_summary(session, row: NotificationActionToken) -> dict:
    from courtpay.services.notifications.actions.specs import description_for

    notification = await session.get(Notification, row.notification_id)
    member = await session.get(TenantMember, row.member_id)
    return {
        "action": row.action,
        "target_type": row.target_type,
        "description": (
            description_for(notification.type, row.action, notification.notif_metadata)
            if notification
            else ""
        ),
        **_notification_fields(notification),
        "member_name": member.name if member else "",
        "expires_at": row.expires_at.isoformat(),
    }


@router.get("/{token}")
async def preview_action(
    token: str, db: Annotated[AsyncSession, Depends(get_db, scope="function")]
):
    """What this link would do — read-only."""
    row = await _resolve_live(db, token)
    return await _notification_summary(db, row)


@router.post("/{token}")
async def run_action(
    token: str,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db, scope="function")],
):
    """Perform the decision this link carries."""
    _throttle(request)
    try:
        # Consume and execute in one transaction with the fixed lock order.
        return await executor.execute(db, token)
    except ActionInvalid as exc:
        _raise(exc.code, str(exc))
