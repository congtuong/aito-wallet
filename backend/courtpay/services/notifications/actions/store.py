"""Mint, resolve and revoke action-token rows.

The row is the lifecycle; :mod:`tokens` turns it into the URL string. Minting
happens in the same transaction as the notification, so a message can never go
out without its link rows.
"""

from __future__ import annotations

import logging
import uuid

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.models.notification import Notification
from courtpay.models.notification_action_token import NotificationActionToken
from courtpay.models.tenant_member import TenantMember
from courtpay.services.notifications.actions import digest, tokens
from courtpay.services.notifications.actions.specs import (
    ACTION_SPECS,
    EVENT_TYPES,
    is_topup_review,
    target_for,
)
from courtpay.shared.time import now_naive_utc

logger = logging.getLogger(__name__)


def _is_payer_info(notification: Notification) -> bool:
    """A top-up row for the payer, who cannot decide it."""
    metadata = notification.notif_metadata or {}
    return is_topup_review(notification.type, metadata) and not metadata.get(
        "can_decide"
    )


def _action_target(notification: Notification, specs) -> tuple | None:
    target = target_for(notification.type, notification.notif_metadata)
    if not specs or target is None:
        return None
    return target


def _token_rows(
    session: AsyncSession,
    notification: Notification,
    specs,
    target_type: str,
    target_id: uuid.UUID,
    terms: str,
) -> list[NotificationActionToken]:
    rows = []
    for spec in specs:
        row = NotificationActionToken(
            notification_id=notification.id,
            member_id=notification.member_id,
            tenant_id=notification.tenant_id,
            action=spec.id,
            target_type=target_type,
            target_id=target_id,
            terms_digest=terms,
            expires_at=tokens.expires_at(),
        )
        session.add(row)
        rows.append(row)
    return rows


async def _event_rsvp_blocked(
    session: AsyncSession, notification: Notification
) -> bool:
    """An event link is only actionable while voting is open, for an account.

    A closed event's vote route returns 409, and a ghost (no account) cannot
    call it at all, so minting there would only create dead links.
    """
    if notification.type not in EVENT_TYPES:
        return False
    metadata = notification.notif_metadata or {}
    if metadata.get("event_status") != "open":
        return True
    if notification.member_id is None:
        return True
    member = await session.get(TenantMember, notification.member_id)
    return member is None or member.user_id is None


async def mint_for(
    session: AsyncSession, notification: Notification
) -> list[NotificationActionToken]:
    """Create one row per action this notification carries."""
    specs = ACTION_SPECS.get(notification.type)
    target = _action_target(notification, specs)
    if target is None:
        return []
    if _is_payer_info(notification):
        # Only staff may decide a top-up; a payer-facing info row gets no
        # buttons, while the staff copy is minted with can_decide=True.
        return []
    if await _event_rsvp_blocked(session, notification):
        return []
    if not tokens.configured():
        logger.warning(
            "ACTION_TOKEN_SECRET is not configured: %s notification has no action buttons",
            notification.type,
        )
        return []
    target_type, target_id = target
    terms = await digest.digest_for(session, target_type, target_id)
    if terms is None:
        return []

    # A new round (edited terms) replaces this member's old links. Scoped to
    # the member: a cash-out asks every voter separately, and one voter's
    # notification must not revoke another voter's link.
    await revoke_for_member_target(
        session, notification.member_id, target_type, target_id
    )
    rows = _token_rows(session, notification, specs, target_type, target_id, terms)
    await session.flush()
    return rows


async def resolve(session: AsyncSession, token: str) -> NotificationActionToken | None:
    """The row this token was minted for, if the signature still matches."""
    row_id = tokens.token_row_id(token)
    if row_id is None:
        return None
    row = await session.get(NotificationActionToken, row_id)
    if row is None or not tokens.signature_matches(token, row):
        return None
    return row


async def revoke_for_member_target(
    session: AsyncSession,
    member_id: uuid.UUID,
    target_type: str,
    target_id: uuid.UUID,
) -> None:
    """A member decided: their other links on the same target are spent."""
    rows = (
        await session.execute(
            select(NotificationActionToken).where(
                NotificationActionToken.member_id == member_id,
                NotificationActionToken.target_type == target_type,
                NotificationActionToken.target_id == target_id,
                NotificationActionToken.used_at.is_(None),
                NotificationActionToken.revoked_at.is_(None),
            )
        )
    ).scalars()
    for row in rows:
        row.revoked_at = now_naive_utc()
    await session.flush()


def _drop_actions(notification: Notification) -> None:
    """Remove the decision buttons from one notification.

    The metadata column is JSONB: an in-place edit is invisible to the unit
    of work, so the replacement is a new dict.
    """
    metadata = notification.notif_metadata
    if not metadata or "actions" not in metadata:
        return
    remainder = {key: value for key, value in metadata.items() if key != "actions"}
    notification.notif_metadata = remainder or None


async def _notifications_for_token_query(
    session: AsyncSession, stmt
) -> list[Notification]:
    """The notifications linked by every token row the query selects."""
    notification_ids = set((await session.execute(stmt)).scalars().all())
    if not notification_ids:
        return []
    return list(
        (
            await session.execute(
                select(Notification).where(Notification.id.in_(notification_ids))
            )
        )
        .scalars()
        .all()
    )


def _mark_action_taken(notification: Notification) -> None:
    """Record the decision on the notification itself.

    The marker outlives the token rows (which are deleted after 30 days), so a
    replayed request from a cached inbox card is refused even then.
    """
    metadata = {
        key: value
        for key, value in (notification.notif_metadata or {}).items()
        if key != "actions"
    }
    metadata["action_taken"] = now_naive_utc().isoformat()
    notification.notif_metadata = metadata


async def guard_notification_action(
    session: AsyncSession,
    *,
    notification_id: uuid.UUID,
    member_id: uuid.UUID,
    target_type: str,
    target_id: uuid.UUID,
) -> None:
    """Claim the one decision an inbox card may make.

    The card's URL carries its notification id. The caller runs this once the
    target lock is held, so the claim and the decision commit together: two
    clicks — same button or the opposite one — cannot both reach the service.
    A deliberate vote from the cash-out/settlement page does not carry the id
    and keeps working.
    """
    notification = await session.get(
        Notification, notification_id, with_for_update=True
    )
    if notification is None or notification.member_id != member_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="notification_not_found"
        )
    expected = target_for(notification.type, notification.notif_metadata)
    if expected != (target_type, target_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="notification_not_found"
        )
    if (notification.notif_metadata or {}).get("action_taken"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="notification_action_taken"
        )
    # Rows from before the marker existed: a spent or revoked set means the
    # decision was taken (link or an earlier app press) even without markers.
    rows = (
        await session.execute(
            select(
                NotificationActionToken.used_at,
                NotificationActionToken.revoked_at,
            ).where(
                NotificationActionToken.notification_id == notification_id,
                NotificationActionToken.member_id == member_id,
                NotificationActionToken.target_type == target_type,
                NotificationActionToken.target_id == target_id,
            )
        )
    ).all()
    if rows and all(
        used_at is not None or revoked_at is not None for used_at, revoked_at in rows
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="notification_action_taken"
        )
    _mark_action_taken(notification)
    await session.flush()


async def settle_for_member(
    session: AsyncSession,
    member_id: uuid.UUID,
    target_type: str,
    target_id: uuid.UUID,
) -> None:
    """The member decided: their notification is read and no longer actionable.

    Called after *every* decision — the link path and the authenticated app
    path — so the inbox shows the same state whichever button was pressed.
    """
    notifications = await _notifications_for_token_query(
        session,
        select(NotificationActionToken.notification_id).where(
            NotificationActionToken.member_id == member_id,
            NotificationActionToken.target_type == target_type,
            NotificationActionToken.target_id == target_id,
        ),
    )
    await revoke_for_member_target(session, member_id, target_type, target_id)
    for notification in notifications:
        if notification.member_id != member_id:
            continue
        notification.is_read = True
        _mark_action_taken(notification)
    await session.flush()


async def revoke_for_target(
    session: AsyncSession,
    target_type: str,
    target_id: uuid.UUID,
    *,
    only_unused: bool = True,
) -> None:
    """The target reached a terminal state: every link for it is dead."""
    notifications = await _notifications_for_token_query(
        session,
        select(NotificationActionToken.notification_id).where(
            NotificationActionToken.target_type == target_type,
            NotificationActionToken.target_id == target_id,
        ),
    )
    stmt = select(NotificationActionToken).where(
        NotificationActionToken.target_type == target_type,
        NotificationActionToken.target_id == target_id,
    )
    if only_unused:
        stmt = stmt.where(
            NotificationActionToken.used_at.is_(None),
            NotificationActionToken.revoked_at.is_(None),
        )
    rows = (await session.execute(stmt)).scalars()
    for row in rows:
        row.revoked_at = now_naive_utc()
    # A closed target cannot be decided from the inbox either. Only the
    # buttons go: a member who never read the message still has to see it.
    for notification in notifications:
        _drop_actions(notification)
    await session.flush()


async def _live_action_ids(
    session: AsyncSession, notification_ids: list[uuid.UUID]
) -> dict[uuid.UUID, set[str]] | None:
    """Action ids whose token is still spendable, per notification.

    ``None`` means the token layer is off, so the caller must not filter:
    in-app buttons work off the authenticated endpoints and stay valid there.
    """
    if not tokens.configured():
        return None
    rows = await session.execute(
        select(
            NotificationActionToken.notification_id,
            NotificationActionToken.action,
        ).where(
            NotificationActionToken.notification_id.in_(notification_ids),
            NotificationActionToken.used_at.is_(None),
            NotificationActionToken.revoked_at.is_(None),
        )
    )
    live: dict[uuid.UUID, set[str]] = {}
    for notification_id, action in rows.all():
        live.setdefault(notification_id, set()).add(action)
    return live


def _card_action(action: dict, notification_id: uuid.UUID) -> dict:
    """The same button, tagged so the write can be tied to this card."""
    url = str(action.get("url") or "")
    joiner = "&" if "?" in url else "?"
    return {**action, "url": f"{url}{joiner}notification_id={notification_id}"}


async def visible_metadata(
    session: AsyncSession, notifications: list[Notification]
) -> dict[uuid.UUID, dict | None]:
    """Each notification's metadata as the inbox may render it.

    Dead action buttons are removed (read-side mirror of
    :func:`settle_for_member`), and live ones carry their notification id so
    an in-app press can claim the one decision the card carries.
    """
    candidate_ids = {
        notification.id
        for notification in notifications
        if (notification.notif_metadata or {}).get("actions")
        and notification.type in ACTION_SPECS
    }
    if not candidate_ids:
        return {
            notification.id: notification.notif_metadata
            for notification in notifications
        }
    live = await _live_action_ids(session, list(candidate_ids))
    visible: dict[uuid.UUID, dict | None] = {}
    for notification in notifications:
        metadata = notification.notif_metadata
        if notification.id not in candidate_ids:
            visible[notification.id] = metadata
            continue
        allowed = None if live is None else live.get(notification.id, set())
        kept = [
            _card_action(action, notification.id)
            for action in (metadata or {}).get("actions", ())
            if isinstance(action, dict)
            and (allowed is None or action.get("id") in allowed)
        ]
        if kept:
            visible[notification.id] = {**metadata, "actions": kept}
        else:
            visible[notification.id] = {
                key: value for key, value in metadata.items() if key != "actions"
            } or None
    return visible


async def cleanup_expired(session: AsyncSession) -> int:
    """Drop rows whose links can no longer work."""
    result = await session.execute(
        delete(NotificationActionToken).where(
            NotificationActionToken.expires_at < now_naive_utc()
        )
    )
    return result.rowcount or 0


def _spec_maps(notification_type: str) -> tuple[dict, dict]:
    """The specs by id, and their declared order, for one notification type."""
    from courtpay.services.notifications.actions.specs import ACTION_SPECS

    specs_list = ACTION_SPECS.get(notification_type, ())
    return (
        {spec.id: spec for spec in specs_list},
        {spec.id: index for index, spec in enumerate(specs_list)},
    )


async def link_rows(
    session: AsyncSession, notification: Notification
) -> list[tuple[str, str, str, str]]:
    """(action id, label, variant, token) for every still-usable action."""
    if not tokens.configured():
        return []
    specs, order = _spec_maps(notification.type)
    rows = (
        await session.execute(
            select(NotificationActionToken).where(
                NotificationActionToken.notification_id == notification.id,
                NotificationActionToken.used_at.is_(None),
                NotificationActionToken.revoked_at.is_(None),
                NotificationActionToken.expires_at >= now_naive_utc(),
            )
        )
    ).scalars()
    # Database order is unspecified; the buttons follow the spec order so the
    # destructive action never renders before the primary one.
    ordered = sorted(rows, key=lambda row: order.get(row.action, len(order)))
    links = []
    for row in ordered:
        spec = specs.get(row.action)
        if spec is None:
            continue
        links.append((row.action, spec.label, spec.variant, tokens.encode(row)))
    return links


async def cleanup_action_tokens(ctx: dict | None = None) -> None:
    """ARQ cron: drop links that can no longer work."""
    from courtpay.database import async_session

    async with async_session() as session:
        removed = await cleanup_expired(session)
        await session.commit()
    if removed:
        import logging

        logging.getLogger(__name__).info("Removed %s expired action tokens", removed)
