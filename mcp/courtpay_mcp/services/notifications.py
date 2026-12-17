"""Transactional notifications for MCP-authored mutations.

The MCP tools write directly to the shared database, bypassing the backend
services that normally enqueue notifications and mint action-link rows. This
module mirrors that notification contract so an agent-driven create, update,
close, cancel or delete produces the same outbox rows, delivery channels,
action tokens and revocations as the web app.

Keep the digests, URLs, copy and token lifecycle aligned with
``backend/courtpay/services/notifications``.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Any, NamedTuple

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay_mcp.config import settings
from courtpay_mcp.models.bank_config import BankConfig
from courtpay_mcp.models.cash_out import (
    CashOut,
    CashOutLineItem,
    CashOutLineSplit,
)
from courtpay_mcp.models.event import Event, EventVote
from courtpay_mcp.models.notification import Notification
from courtpay_mcp.models.notification_action_token import NotificationActionToken
from courtpay_mcp.models.settlement import SettlementBatch
from courtpay_mcp.models.telegram_link import TelegramLink
from courtpay_mcp.models.tenant_member import TenantMember
from courtpay_mcp.models.transfer import Transfer
from courtpay_mcp.models.user import User

ALL_CHANNELS: tuple[str, ...] = ("in_app", "telegram", "email")
OPEN_TRANSFER_STATUSES: tuple[str, ...] = (
    "pending",
    "progressing",
    "partially_paid",
)
STAFF_ROLES = frozenset({"owner", "admin", "tenant_admin"})
TOKEN_TTL = timedelta(days=30)

TARGET_KEYS: dict[str, tuple[str, str]] = {
    "cash_out_approval": ("cash_out", "cash_out_id"),
    "transfer_approval": ("transfer", "payment_id"),
    "settlement_created": ("settlement", "batch_id"),
    "event_created": ("event", "event_id"),
    "event_reminder": ("event", "event_id"),
}
EVENT_TYPES = frozenset({"event_created", "event_reminder"})
ACTION_IDS: dict[str, tuple[str, ...]] = {
    "cash_out_approval": ("approve", "reject"),
    "transfer_approval": ("approve", "reject"),
    "settlement_created": ("confirm",),
    "event_created": ("join", "decline"),
    "event_reminder": ("join", "decline"),
}

_LINKS: dict[str, tuple[str, str]] = {
    "cash_out_created": (
        "/t/{tenant}/finance?cashOut={cash_out}",
        "/t/{tenant}/share/expenses",
    ),
    "cash_out_closed": (
        "/t/{tenant}/finance?cashOut={cash_out}",
        "/t/{tenant}/share/expenses",
    ),
    "cash_out_approval": (
        "/t/{tenant}/finance?cashOut={cash_out}",
        "/t/{tenant}/share/expenses",
    ),
    "event_created": (
        "/t/{tenant}/events",
        "/t/{tenant}/share/events",
    ),
    "event_reminder": (
        "/t/{tenant}/events",
        "/t/{tenant}/share/events",
    ),
    "event_converted": (
        "/t/{tenant}/finance?cashOut={cash_out}",
        "/t/{tenant}/share/expenses",
    ),
    "debt_transfer_created": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "settlement_created": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "settlement_confirmed": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "settlement_received": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "settlement_payment_requested": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "transfer_approval": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
    "transfer_topup_submitted": (
        "/t/{tenant}/finance?tab=settle",
        "/t/{tenant}/share/settle",
    ),
}


def _now_naive_utc() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _empty_entry() -> dict[str, Any]:
    return {
        "status": "pending",
        "attempts": 0,
        "next_retry_at": None,
        "claim_id": None,
        "lease_expires_at": None,
        "delivered_at": None,
        "last_error": None,
    }


def links_for(
    notification_type: str,
    tenant_id: uuid.UUID,
    metadata: dict | None,
) -> dict[str, str] | None:
    shape = _LINKS.get(notification_type)
    if shape is None:
        return None
    app_path, portal_path = shape
    meta = metadata or {}
    cash_out = meta.get("cash_out_id")
    app = meta.get("deep_link")
    if not isinstance(app, str) or not app.strip():
        app = app_path.format(tenant=tenant_id, cash_out=str(cash_out or ""))
        if app.endswith("cashOut="):
            app = app[: -len("?cashOut=")]
    share = meta.get("deep_link_share")
    if not isinstance(share, str) or not share.strip():
        share = portal_path.format(tenant=tenant_id)
    return {"app": app, "share": share}


def target_for(
    notification_type: str, metadata: dict | None
) -> tuple[str, uuid.UUID] | None:
    spec = TARGET_KEYS.get(notification_type)
    if spec is None:
        return None
    target_type, key = spec
    raw = (metadata or {}).get(key)
    if raw is None:
        return None
    try:
        return target_type, uuid.UUID(str(raw))
    except (TypeError, ValueError):
        return None


def _sha(payload: object) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


async def _cash_out_digest(session: AsyncSession, target_id: uuid.UUID) -> str | None:
    cash_out = await session.get(CashOut, target_id)
    if cash_out is None:
        return None
    splits = (
        await session.execute(
            select(CashOutLineSplit.member_id, CashOutLineSplit.share_amount)
            .join(
                CashOutLineItem,
                CashOutLineItem.id == CashOutLineSplit.cash_out_line_item_id,
            )
            .where(CashOutLineItem.cash_out_id == target_id)
        )
    ).all()
    shares: dict[str, int] = {}
    for member_id, amount in splits:
        shares[str(member_id)] = shares.get(str(member_id), 0) + int(amount)
    return _sha(
        {
            "id": str(cash_out.id),
            "paid_by": str(cash_out.paid_by),
            "total": cash_out.total_amount,
            "discount": cash_out.discount_amount,
            "status": cash_out.status,
            "shares": shares,
        }
    )


async def _transfer_digest(session: AsyncSession, target_id: uuid.UUID) -> str | None:
    transfer = await session.get(Transfer, target_id)
    if transfer is None:
        return None
    return _sha(
        {
            "id": str(transfer.id),
            "from": str(transfer.from_member_id),
            "to": str(transfer.to_member_id),
            "amount": transfer.amount,
            "paid": transfer.paid_amount,
            "status": transfer.status,
        }
    )


async def _settlement_digest(session: AsyncSession, target_id: uuid.UUID) -> str | None:
    batch = await session.get(SettlementBatch, target_id)
    if batch is None:
        return None
    return _sha(
        {
            "id": str(batch.id),
            "from": str(batch.from_member_id),
            "to": str(batch.to_member_id),
            "total": batch.total_amount,
            "count": batch.transfer_count,
            "paid": batch.paid_amount,
            "status": batch.status,
        }
    )


async def _event_digest(session: AsyncSession, target_id: uuid.UUID) -> str | None:
    event = await session.get(Event, target_id)
    if event is None:
        return None
    return _sha(
        {
            "id": str(event.id),
            "title": event.title,
            "status": event.status,
            "start": event.start_time,
            "end": event.end_time,
            "location": event.location,
        }
    )


_DIGESTS = {
    "cash_out": _cash_out_digest,
    "transfer": _transfer_digest,
    "settlement": _settlement_digest,
    "event": _event_digest,
}


async def digest_for(
    session: AsyncSession, target_type: str, target_id: uuid.UUID
) -> str | None:
    fn = _DIGESTS.get(target_type)
    if fn is None:
        return None
    return await fn(session, target_id)


class _ChannelPreferences(NamedTuple):
    has_user: bool
    telegram: bool
    email: bool
    telegram_linked: bool
    email_address: str | None

    @property
    def telegram_available(self) -> bool:
        return bool(settings.TELEGRAM_BOT_TOKEN) and self.telegram_linked

    @property
    def email_available(self) -> bool:
        return bool(
            settings.EMAIL_ENABLED and settings.SMTP_HOST and self.email_address
        )


async def _load_member_preferences(
    session: AsyncSession, member_id: uuid.UUID
) -> _ChannelPreferences:
    member = await session.get(TenantMember, member_id)
    if member is None or member.user_id is None:
        return _ChannelPreferences(False, False, False, False, None)
    user = await session.get(User, member.user_id)
    if user is None:
        return _ChannelPreferences(False, False, False, False, None)
    telegram_linked = bool(
        (
            await session.execute(
                select(
                    exists().where(
                        TelegramLink.user_id == user.id,
                        TelegramLink.telegram_chat_id.isnot(None),
                        TelegramLink.telegram_chat_id != "",
                        TelegramLink.telegram_chat_id.notlike("-%"),
                    )
                )
            )
        ).scalar()
    )
    return _ChannelPreferences(
        has_user=True,
        telegram=bool(user.notify_telegram),
        email=bool(user.notify_email),
        telegram_linked=telegram_linked,
        email_address=user.email,
    )


def _effective_channels(
    requested: Iterable[str], preferences: _ChannelPreferences
) -> tuple[str, ...]:
    if not preferences.has_user:
        return ("in_app",)
    requested_set = set(requested)
    channels = ["in_app"]
    if (
        "telegram" in requested_set
        and preferences.telegram
        and preferences.telegram_available
    ):
        channels.append("telegram")
    if "email" in requested_set and preferences.email and preferences.email_available:
        channels.append("email")
    return tuple(channels)


class NotificationOutbox:
    """Insert notification rows and mint their action-link tokens."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self._preferences_cache: dict[uuid.UUID, _ChannelPreferences] = {}

    async def enqueue(
        self,
        *,
        tenant_id: uuid.UUID,
        member_id: uuid.UUID | None,
        type: str,
        title: str,
        message: str | None,
        notif_metadata: dict | None,
        channels: Iterable[str] = ALL_CHANNELS,
    ) -> Notification:
        requested = tuple(dict.fromkeys(channels))
        if member_id is not None:
            preferences = self._preferences_cache.get(member_id)
            if preferences is None:
                preferences = await _load_member_preferences(self.session, member_id)
                self._preferences_cache[member_id] = preferences
            requested = _effective_channels(requested, preferences)

        metadata = dict(notif_metadata or {})
        links = links_for(type, tenant_id, metadata)
        if links is not None:
            metadata["links"] = links
        if type in ACTION_IDS and target_for(type, metadata) is None:
            raise ValueError(
                f"{type} notification needs its target id in notif_metadata"
            )
        notification = Notification(
            tenant_id=tenant_id,
            member_id=member_id,
            type=type,
            title=title,
            message=message,
            notif_metadata=metadata,
            is_read=False,
            delivery_status={channel: _empty_entry() for channel in requested},
        )
        self.session.add(notification)
        await self.session.flush()
        await mint_for(self.session, notification)
        return notification


def _is_payer_info(notification: Notification) -> bool:
    metadata = notification.notif_metadata or {}
    return (
        notification.type == "transfer_approval"
        and metadata.get("transfer_kind") == "topup"
        and not metadata.get("can_decide")
    )


async def _event_rsvp_blocked(
    session: AsyncSession, notification: Notification
) -> bool:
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
    action_ids = ACTION_IDS.get(notification.type)
    target = target_for(notification.type, notification.notif_metadata)
    if not action_ids or target is None:
        return []
    if _is_payer_info(notification) or await _event_rsvp_blocked(
        session, notification
    ):
        return []
    target_type, target_id = target
    terms = await digest_for(session, target_type, target_id)
    if terms is None:
        return []

    await revoke_for_member_target(
        session, notification.member_id, target_type, target_id
    )
    expires_at = _now_naive_utc() + TOKEN_TTL
    rows: list[NotificationActionToken] = []
    for action_id in action_ids:
        row = NotificationActionToken(
            notification_id=notification.id,
            member_id=notification.member_id,
            tenant_id=notification.tenant_id,
            action=action_id,
            target_type=target_type,
            target_id=target_id,
            terms_digest=terms,
            expires_at=expires_at,
        )
        session.add(row)
        rows.append(row)
    await session.flush()
    return rows


async def revoke_for_member_target(
    session: AsyncSession,
    member_id: uuid.UUID,
    target_type: str,
    target_id: uuid.UUID,
) -> None:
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
    now = _now_naive_utc()
    for row in rows:
        row.revoked_at = now
    await session.flush()


def _drop_actions(notification: Notification) -> None:
    metadata = notification.notif_metadata
    if not metadata or "actions" not in metadata:
        return
    remainder = {key: value for key, value in metadata.items() if key != "actions"}
    notification.notif_metadata = remainder or None


def _mark_action_taken(notification: Notification) -> None:
    metadata = {
        key: value
        for key, value in (notification.notif_metadata or {}).items()
        if key != "actions"
    }
    metadata["action_taken"] = _now_naive_utc().isoformat()
    notification.notif_metadata = metadata


async def _notifications_for_tokens(
    session: AsyncSession, notification_ids: set[uuid.UUID]
) -> list[Notification]:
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


async def settle_for_member(
    session: AsyncSession,
    member_id: uuid.UUID,
    target_type: str,
    target_id: uuid.UUID,
) -> None:
    notification_ids = set(
        (
            await session.execute(
                select(NotificationActionToken.notification_id).where(
                    NotificationActionToken.member_id == member_id,
                    NotificationActionToken.target_type == target_type,
                    NotificationActionToken.target_id == target_id,
                )
            )
        )
        .scalars()
        .all()
    )
    notifications = await _notifications_for_tokens(session, notification_ids)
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
    notification_ids = set(
        (
            await session.execute(
                select(NotificationActionToken.notification_id).where(
                    NotificationActionToken.target_type == target_type,
                    NotificationActionToken.target_id == target_id,
                )
            )
        )
        .scalars()
        .all()
    )
    notifications = await _notifications_for_tokens(session, notification_ids)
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
    now = _now_naive_utc()
    for row in rows:
        row.revoked_at = now
    for notification in notifications:
        _drop_actions(notification)
    await session.flush()


# ── Cash-out notifications ───────────────────────────────────────────────────


def _cash_out_actions(cash_out: CashOut) -> dict:
    return {
        "actions": [
            {
                "id": "approve",
                "label": "Xác nhận",
                "url": (
                    f"/api/tenants/{cash_out.tenant_id}/cash-outs/"
                    f"{cash_out.id}/approve"
                ),
                "method": "POST",
                "variant": "primary",
            },
            {
                "id": "reject",
                "label": "Từ chối",
                "url": (
                    f"/api/tenants/{cash_out.tenant_id}/cash-outs/"
                    f"{cash_out.id}/reject"
                ),
                "method": "POST",
                "variant": "destructive",
            },
        ]
    }


async def notify_cash_out_created(
    session: AsyncSession, cash_out: CashOut
) -> None:
    await NotificationOutbox(session).enqueue(
        tenant_id=cash_out.tenant_id,
        member_id=cash_out.paid_by,
        type="cash_out_created",
        title=f"Hóa đơn mới: {cash_out.title}",
        message=(
            f"Bạn đã tạo hóa đơn '{cash_out.title}' "
            f"với tổng {cash_out.total_amount:,} VND."
        ),
        notif_metadata={"cash_out_id": str(cash_out.id)},
        channels=ALL_CHANNELS,
    )


async def notify_cash_out_approvals(
    session: AsyncSession,
    cash_out: CashOut,
    *,
    member_totals: dict[uuid.UUID, int] | None = None,
) -> None:
    if member_totals is None:
        from courtpay_mcp.repositories.cash_out_repo import CashOutRepo

        member_totals, _ = await CashOutRepo(session)._load_line_splits(cash_out.id)
    voter_ids = sorted(
        (member_id for member_id, amount in member_totals.items() if amount > 0),
        key=str,
    )
    required = len(voter_ids) // 2 + 1 if voter_ids else 0
    payer = await session.get(TenantMember, cash_out.paid_by)
    actions = _cash_out_actions(cash_out)
    outbox = NotificationOutbox(session)
    for member_id in voter_ids:
        share = member_totals.get(member_id, 0)
        await outbox.enqueue(
            tenant_id=cash_out.tenant_id,
            member_id=member_id,
            type="cash_out_approval",
            title=f"Xác nhận hóa đơn: {cash_out.title}",
            message=(
                f"Hóa đơn '{cash_out.title}' cần bạn xác nhận phần {share:,} VND."
            ),
            notif_metadata={
                "cash_out_id": str(cash_out.id),
                "share_amount": share,
                "total_amount": cash_out.total_amount,
                "required_approvals": required,
                "participant_count": len(voter_ids),
                **({"payer_name": payer.name} if payer else {}),
                **actions,
            },
            channels=ALL_CHANNELS,
        )


async def _transfers_by_debtor(
    session: AsyncSession, cash_out: CashOut
) -> dict[uuid.UUID, Transfer]:
    stmt = select(Transfer).where(
        Transfer.cash_out_id == cash_out.id,
        Transfer.to_member_id == cash_out.paid_by,
        Transfer.from_member_id.isnot(None),
    )
    rows = list((await session.execute(stmt)).scalars().all())
    status_rank = {
        "pending": 4,
        "progressing": 3,
        "partially_paid": 2,
        "completed": 1,
        "cancelled": 0,
        "rejected": 0,
    }
    by_debtor: dict[uuid.UUID, Transfer] = {}
    for transfer in rows:
        current = by_debtor.get(transfer.from_member_id)
        candidate_rank = (
            status_rank.get(transfer.status, 0),
            transfer.split_id is None,
            transfer.created_at.timestamp() if transfer.created_at else 0,
        )
        if current is None:
            by_debtor[transfer.from_member_id] = transfer
            continue
        current_rank = (
            status_rank.get(current.status, 0),
            current.split_id is None,
            current.created_at.timestamp() if current.created_at else 0,
        )
        if candidate_rank > current_rank:
            by_debtor[transfer.from_member_id] = transfer
    return by_debtor


async def _resolve_creditor_bank_details(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    creditor_member_id: uuid.UUID,
) -> dict[str, str] | None:
    """Explicit config -> tenant default -> creditor profile -> any config."""
    default_config = (
        await session.execute(
            select(BankConfig).where(
                BankConfig.tenant_id == tenant_id,
                BankConfig.is_default.is_(True),
            )
        )
    ).scalar_one_or_none()
    if default_config and default_config.bank_bin:
        return _config_payload(default_config)

    creditor = await session.get(TenantMember, creditor_member_id)
    if creditor and creditor.user_id:
        user = await session.get(User, creditor.user_id)
        if user and all(
            [
                user.bank_bin,
                user.bank_account_number,
                user.bank_account_name,
            ]
        ):
            return {
                "bank_bin": user.bank_bin,
                "bank_account_number": user.bank_account_number,
                "bank_account_name": user.bank_account_name,
            }

    fallback = (
        await session.execute(
            select(BankConfig)
            .where(BankConfig.tenant_id == tenant_id)
            .order_by(BankConfig.created_at.asc(), BankConfig.id.asc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if fallback and fallback.bank_bin:
        return _config_payload(fallback)
    return None


def _config_payload(config: BankConfig) -> dict[str, str]:
    return {
        "bank_bin": config.bank_bin,
        "bank_account_number": config.bank_account_number,
        "bank_account_name": config.bank_account_name,
    }


async def notify_cash_out_closed(
    session: AsyncSession, cash_out: CashOut
) -> None:
    from courtpay_mcp.repositories.cash_out_repo import CashOutRepo
    from courtpay_mcp.tools._bankqr import build_bank_qr_payload

    member_totals, _ = await CashOutRepo(session)._load_line_splits(cash_out.id)
    transfers_by_debtor = await _transfers_by_debtor(session, cash_out)
    payer = await session.get(TenantMember, cash_out.paid_by)
    bank_details = await _resolve_creditor_bank_details(
        session,
        tenant_id=cash_out.tenant_id,
        creditor_member_id=cash_out.paid_by,
    )
    outbox = NotificationOutbox(session)
    for member_id, share in member_totals.items():
        if member_id == cash_out.paid_by or share <= 0:
            continue
        transfer = transfers_by_debtor.get(member_id)
        if transfer is None or transfer.status not in (
            "pending",
            "progressing",
            "partially_paid",
        ):
            continue
        amount_due = transfer.amount - (transfer.paid_amount or 0)
        if amount_due <= 0:
            continue
        transfer_content = f"BM{transfer.id.hex.upper()}"
        qr_payload = None
        if bank_details:
            qr_payload = build_bank_qr_payload(
                bank_bin=bank_details["bank_bin"],
                bank_account_number=bank_details["bank_account_number"],
                amount=amount_due,
                transfer_content=transfer_content,
                bank_account_name=bank_details["bank_account_name"],
            )
        metadata: dict[str, Any] = {
            "cash_out_id": str(cash_out.id),
            "share_amount": amount_due,
            "total_amount": cash_out.total_amount,
            "transfer_content": transfer_content,
        }
        if payer:
            metadata["payer_name"] = payer.name
        if qr_payload is not None:
            metadata["qr_payload"] = qr_payload
        if bank_details is not None:
            metadata["bank_details"] = bank_details
        await outbox.enqueue(
            tenant_id=cash_out.tenant_id,
            member_id=member_id,
            type="cash_out_closed",
            title=f"Hóa đơn đã đóng: {cash_out.title}",
            message=(
                f"Hóa đơn '{cash_out.title}' đã đóng. "
                f"Bạn cần thanh toán {amount_due:,} VND."
            ),
            notif_metadata=metadata,
            channels=ALL_CHANNELS,
        )


async def finalize_new_cash_out(
    session: AsyncSession,
    cash_out: CashOut,
    cash_out_repo: Any,
) -> CashOut:
    """Emit creation/approval notifications and auto-close a sole payer."""
    await notify_cash_out_created(session, cash_out)
    member_totals, _ = await cash_out_repo._load_line_splits(cash_out.id)
    voters = {member_id for member_id, amount in member_totals.items() if amount > 0}
    if voters - {cash_out.paid_by}:
        await notify_cash_out_approvals(
            session, cash_out, member_totals=member_totals
        )
        return cash_out
    closed = await cash_out_repo.close_and_update_balances(
        cash_out.id, cash_out.tenant_id
    )
    await notify_cash_out_closed(session, closed)
    await revoke_for_target(session, "cash_out", closed.id)
    return closed


async def notify_cash_out_terms_changed(
    session: AsyncSession, cash_out: CashOut
) -> None:
    """Old approval links are dead; pending terms go back to the voters."""
    await revoke_for_target(session, "cash_out", cash_out.id)
    if cash_out.status != "pending_approval":
        return
    from courtpay_mcp.repositories.cash_out_repo import CashOutRepo

    member_totals, _ = await CashOutRepo(session)._load_line_splits(cash_out.id)
    voters = {member_id for member_id, amount in member_totals.items() if amount > 0}
    if voters - {cash_out.paid_by}:
        await notify_cash_out_approvals(
            session, cash_out, member_totals=member_totals
        )


# ── Transfer / payment-review notifications ──────────────────────────────────


def _review_actions(transfer: Transfer) -> dict:
    return {
        "actions": [
            {
                "id": "approve",
                "label": "Chấp nhận",
                "url": f"/api/tenants/{transfer.tenant_id}/payments/{transfer.id}/approve",
                "method": "POST",
                "variant": "primary",
            },
            {
                "id": "reject",
                "label": "Từ chối",
                "url": f"/api/tenants/{transfer.tenant_id}/payments/{transfer.id}/reject",
                "method": "POST",
                "variant": "destructive",
            },
        ]
    }


async def decidable_topup_staff(
    session: AsyncSession, tenant_id: uuid.UUID, depositor_id: uuid.UUID
) -> list[TenantMember]:
    stmt = select(TenantMember).where(
        TenantMember.tenant_id == tenant_id,
        TenantMember.role.in_(tuple(STAFF_ROLES)),
        TenantMember.archived_at.is_(None),
        TenantMember.user_id.isnot(None),
    )
    rows = list((await session.execute(stmt)).scalars().all())
    return [member for member in rows if member.id != depositor_id]


async def notify_payment_review_requested(
    session: AsyncSession, transfer: Transfer, sender_name: str
) -> None:
    outbox = NotificationOutbox(session)
    actions = _review_actions(transfer)
    if transfer.from_member_id is None:
        staff = await decidable_topup_staff(
            session, transfer.tenant_id, transfer.to_member_id
        )
        if not staff:
            raise ValueError("Cần một quản trị viên khác xác nhận khoản nộp này")
        depositor = await session.get(TenantMember, transfer.to_member_id)
        depositor_name = depositor.name if depositor else "Ai đó"
        staff_metadata_base = {
            **actions,
            "payment_id": str(transfer.id),
            "amount": transfer.amount,
            "sender_name": sender_name,
            "transfer_kind": "topup",
            "depositor_name": depositor_name,
            "can_decide": True,
        }
        for member in staff:
            await outbox.enqueue(
                tenant_id=transfer.tenant_id,
                member_id=member.id,
                type="transfer_approval",
                title="Xác nhận khoản nộp",
                message=(
                    f"Khoản nộp {transfer.amount:,} VND của {depositor_name} "
                    "đang chờ bạn xác nhận."
                ),
                notif_metadata=staff_metadata_base,
                channels=ALL_CHANNELS,
            )
        await outbox.enqueue(
            tenant_id=transfer.tenant_id,
            member_id=transfer.to_member_id,
            type="transfer_topup_submitted",
            title="Khoản nộp đã gửi",
            message=(
                f"Khoản nộp {transfer.amount:,} VND đang chờ quản trị viên xác nhận."
            ),
            notif_metadata={
                "payment_id": str(transfer.id),
                "amount": transfer.amount,
                "sender_name": sender_name,
                "transfer_kind": "topup",
                "depositor_name": depositor_name,
            },
            channels=ALL_CHANNELS,
        )
        return

    await outbox.enqueue(
        tenant_id=transfer.tenant_id,
        member_id=transfer.to_member_id,
        type="transfer_approval",
        title="Yêu cầu xác nhận thanh toán",
        message=(
            f"{sender_name} đã gửi yêu cầu xác nhận thanh toán "
            f"{transfer.amount:,} VND"
        ),
        notif_metadata={
            **actions,
            "payment_id": str(transfer.id),
            "amount": transfer.amount,
            "sender_name": sender_name,
            "transfer_kind": "debt",
        },
        channels=ALL_CHANNELS,
    )


# ── Settlement notifications ─────────────────────────────────────────────────


def _settlement_actions(batch: SettlementBatch) -> dict:
    return {
        "actions": [
            {
                "id": "confirm",
                "label": "Xác nhận đã nhận tiền",
                "url": f"/api/tenants/{batch.tenant_id}/settlements/{batch.id}/confirm",
                "method": "POST",
                "variant": "primary",
            }
        ]
    }


async def notify_settlement_created(
    session: AsyncSession,
    batch: SettlementBatch,
    *,
    offset_amount: int = 0,
) -> None:
    from_member = await session.get(TenantMember, batch.from_member_id)
    from_name = from_member.name if from_member else None
    actions = _settlement_actions(batch)
    if offset_amount > 0:
        message = (
            f"{from_name} muốn tất toán {batch.total_amount:,} VND (net settlement)"
            if from_name
            else f"Tất toán {batch.total_amount:,} VND (net settlement)"
        )
        metadata = {
            "batch_id": str(batch.id),
            "amount": batch.total_amount,
            "offset_amount": offset_amount,
            "transfer_count": batch.transfer_count,
            "from_name": from_name,
            **actions,
        }
    else:
        message = (
            f"{from_name} muốn tất toán {batch.total_amount:,} VND "
            f"({batch.transfer_count} khoản)"
            if from_name
            else f"Tất toán {batch.total_amount:,} VND ({batch.transfer_count} khoản)"
        )
        metadata = {
            "batch_id": str(batch.id),
            "amount": batch.total_amount,
            "transfer_count": batch.transfer_count,
            "from_name": from_name,
            **actions,
        }
    await NotificationOutbox(session).enqueue(
        tenant_id=batch.tenant_id,
        member_id=batch.to_member_id,
        type="settlement_created",
        title="Yêu cầu tất toán mới",
        message=message,
        notif_metadata=metadata,
        channels=ALL_CHANNELS,
    )


async def notify_settlement_confirmed(
    session: AsyncSession,
    batch: SettlementBatch,
    paid_amount: int,
    completed_count: int,
) -> None:
    to_member = await session.get(TenantMember, batch.to_member_id)
    if to_member:
        message = (
            f"{to_member.name} đã xác nhận tất toán "
            f"{paid_amount:,} VND ({completed_count} khoản)"
        )
    else:
        message = f"Tất toán {paid_amount:,} VND đã xác nhận ({completed_count} khoản)"
    await NotificationOutbox(session).enqueue(
        tenant_id=batch.tenant_id,
        member_id=batch.from_member_id,
        type="settlement_confirmed",
        title="Tất toán đã xác nhận",
        message=message,
        notif_metadata={"batch_id": str(batch.id)},
        channels=ALL_CHANNELS,
    )


async def notify_debtor_transfer_created(
    session: AsyncSession, transfer: Transfer, batch: SettlementBatch
) -> None:
    if transfer.from_member_id is None:
        return
    debtor = await session.get(TenantMember, transfer.from_member_id)
    creditor = await session.get(TenantMember, transfer.to_member_id)
    if not debtor or not creditor:
        return
    desc = (
        f"Nội dung: {transfer.description}"
        if transfer.description
        else "Không có nội dung"
    )
    message = (
        f"Bạn có khoản nợ mới {transfer.amount:,} VND từ {creditor.name}. "
        f"{desc}. "
        f"Tổng dư nợ cần tất toán hiện tại: {batch.total_amount:,} VND."
    )
    await NotificationOutbox(session).enqueue(
        tenant_id=transfer.tenant_id,
        member_id=transfer.from_member_id,
        type="debt_transfer_created",
        title="Khoản nợ mới cần tất toán",
        message=message,
        notif_metadata={"batch_id": str(batch.id)},
        channels=ALL_CHANNELS,
    )


async def reconcile_pair_settlement(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    from_member_id: uuid.UUID | None,
    to_member_id: uuid.UUID | None,
    *,
    bank_config_id: str | None = None,
) -> SettlementBatch | None:
    """Re-point a pair's pending settlement batch at its live transfers.

    Cancel a stale batch (revoking its creditor action) and mint a fresh
    notification when the live totals change. Bookkeeping callers reuse
    this after a transfer is updated, cancelled or deleted.
    """
    if from_member_id is None or to_member_id is None:
        return None
    stmt = select(Transfer).where(
        Transfer.tenant_id == tenant_id,
        Transfer.from_member_id == from_member_id,
        Transfer.to_member_id == to_member_id,
        Transfer.status.in_(OPEN_TRANSFER_STATUSES),
    )
    current_transfers = list((await session.execute(stmt)).scalars().all())
    current_total = sum(
        t.amount - (t.paid_amount or 0) for t in current_transfers
    )

    from courtpay_mcp.tools._settlement_batches import (
        _create_settlement_batch,
        _find_pending_batch,
        _reuse_pending_batch,
    )

    existing = await _find_pending_batch(
        session, tenant_id, from_member_id, to_member_id
    )
    if not current_transfers or current_total <= 0:
        if existing is not None:
            existing.status = "cancelled"
            await revoke_for_target(session, "settlement", existing.id)
            await session.flush()
        return None

    batch = await _reuse_pending_batch(
        session,
        tenant_id,
        from_member_id,
        to_member_id,
        current_transfers,
        current_total,
    )
    if batch is None:
        config_id = bank_config_id
        if config_id is None and existing is not None and existing.bank_config_id:
            config_id = str(existing.bank_config_id)
        batch = await _create_settlement_batch(
            session,
            tenant_id,
            from_member_id,
            to_member_id,
            current_transfers,
            current_total,
            config_id,
        )
        await notify_settlement_created(session, batch)
    return batch


async def cancel_settlements_for_transfers(
    session: AsyncSession,
    transfers: Iterable[Transfer],
) -> None:
    """Revoke review actions and cancel pending batches linked to transfers."""
    from courtpay_mcp.models.settlement import (
        SettlementBatch,
        settlement_batch_transfers,
    )

    ids = [transfer.id for transfer in transfers]
    if not ids:
        return
    for transfer_id in ids:
        await revoke_for_target(session, "transfer", transfer_id)

    batches = list(
        (
            await session.execute(
                select(SettlementBatch)
                .join(
                    settlement_batch_transfers,
                    SettlementBatch.id
                    == settlement_batch_transfers.c.settlement_batch_id,
                )
                .where(
                    settlement_batch_transfers.c.transfer_id.in_(ids),
                    SettlementBatch.status == "pending",
                )
                .distinct()
            )
        )
        .scalars()
        .all()
    )
    for batch in batches:
        batch.status = "cancelled"
        await revoke_for_target(session, "settlement", batch.id)
    await session.flush()


async def notify_transfer_created(
    session: AsyncSession, transfer: Transfer
) -> None:
    """Group a new debt into the pair's pending batch and notify both sides."""
    if transfer.from_member_id is None or transfer.status not in (
        "pending",
        "progressing",
    ):
        return
    batch = await reconcile_pair_settlement(
        session,
        transfer.tenant_id,
        transfer.from_member_id,
        transfer.to_member_id,
    )
    if batch is not None:
        await notify_debtor_transfer_created(session, transfer, batch)


async def transfer_review_sender_name(
    session: AsyncSession, transfer: Transfer
) -> str:
    """The name shown on a payment-review notification for this transfer."""
    party_id = (
        transfer.from_member_id
        if transfer.from_member_id is not None
        else transfer.to_member_id
    )
    party = await session.get(TenantMember, party_id) if party_id else None
    return party.name if party else "Thành viên"


async def notify_event_created(
    session: AsyncSession,
    event: Event,
    *,
    requester: TenantMember,
) -> None:
    """Insert a 'new event' notification for every other active member."""
    stmt = select(TenantMember).where(
        TenantMember.tenant_id == event.tenant_id,
        TenantMember.archived_at.is_(None),
        TenantMember.id != requester.id,
    )
    members = list((await session.execute(stmt)).scalars().all())
    if not members:
        return

    from courtpay_mcp.tools.event_tools import _format_event_when

    when = _format_event_when(event.start_time)
    at = f" vào {when}" if when else ""
    where = f" tại {event.location.strip()}" if (event.location or "").strip() else ""
    message = (
        f'{requester.name} vừa tạo sự kiện "{event.title}"{at}{where}. '
        "Bấm để xem và điểm danh."
    )
    metadata = {
        "event_id": str(event.id),
        "event_status": event.status,
        "deep_link_share": f"/t/{event.tenant_id}/share/events/{event.id}",
    }
    vote_url = f"/api/tenants/{event.tenant_id}/events/{event.id}/vote"
    rsvp_actions = {
        "actions": [
            {
                "id": "join",
                "label": "Tham gia",
                "url": vote_url,
                "method": "POST",
                "variant": "primary",
                "payload": {"vote_kind": "yes"},
            },
            {
                "id": "decline",
                "label": "Không tham gia",
                "url": vote_url,
                "method": "POST",
                "variant": "outline",
                "payload": {"vote_kind": "no"},
            },
        ]
    }
    outbox = NotificationOutbox(session)
    for member in members:
        row_metadata = dict(metadata)
        if member.user_id is not None:
            row_metadata.update(rsvp_actions)
        await outbox.enqueue(
            tenant_id=event.tenant_id,
            member_id=member.id,
            type="event_created",
            title=f"Sự kiện mới: {event.title}",
            message=message,
            notif_metadata=row_metadata,
            channels=ALL_CHANNELS,
        )


async def notify_event_converted(
    session: AsyncSession,
    event: Event,
    cash_out_id: uuid.UUID,
    paid_by_member_id: uuid.UUID,
) -> None:
    """Tell voters and the payer that the event became a shared expense."""
    voter_ids = set(
        (
            await session.execute(
                select(EventVote.voter_member_id).where(
                    EventVote.event_id == event.id
                )
            )
        )
        .scalars()
        .all()
    )
    voter_ids.add(paid_by_member_id)
    deep_link = f"/t/{event.tenant_id}/finance?cashOut={cash_out_id}"
    outbox = NotificationOutbox(session)
    for member_id in voter_ids:
        await outbox.enqueue(
            tenant_id=event.tenant_id,
            member_id=member_id,
            type="event_converted",
            title=f"Event '{event.title}' converted",
            message=(
                f"The event '{event.title}' has been converted to a shared "
                "expense. Tap to view."
            ),
            notif_metadata={"deep_link": deep_link},
            channels=ALL_CHANNELS,
        )
