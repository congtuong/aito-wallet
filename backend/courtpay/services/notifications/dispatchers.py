"""Pure channel dispatchers.

Phase 02 of the outbox rewrite, refactored for inheritance. Each
dispatcher takes a fully-formed ``Notification`` row and either sends
it (telegram, email) or no-ops (in_app — the row was already inserted
by the outbox writer).

Dispatchers RAISE on failure so the worker can mark the channel
``pending`` with the captured error and apply backoff.

Hierarchy:

    NotificationDispatcher (ABC)
    ├── InAppDispatcher
    ├── ExternalMemberDispatcher (resolves member + user)
    │   ├── TelegramDispatcher
    │   └── EmailDispatcher
"""

from __future__ import annotations

import html

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import cast
from dataclasses import dataclass
from email.message import EmailMessage

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from courtpay.config import settings
from courtpay.models.notification import Notification
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.shared import email_templates as tpl
from courtpay.services.notifications.actions.specs import (
    ACTION_SPECS as _ACTION_TYPES,
    description_for,
    is_topup,
)
from courtpay.shared.email import send_email_blocking

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BankDetails:
    """Render-ready bank fields extracted from notification metadata."""

    bank_name: str | None
    bank_bin: str | None
    bank_account_number: str | None
    bank_account_name: str | None

    @property
    def display_name(self) -> str | None:
        return self.bank_short_name or self.bank_name

    @property
    def bank_short_name(self) -> str | None:
        return self.bank_name  # tenant model already stores short_name in name field

    @classmethod
    def from_metadata(cls, metadata: dict | None) -> "BankDetails":
        md = metadata or {}
        raw = md.get("bank_details") or {}
        return cls(
            bank_name=raw.get("bank_short_name") or raw.get("bank_name"),
            bank_bin=raw.get("bank_bin"),
            bank_account_number=raw.get("bank_account_number"),
            bank_account_name=raw.get("bank_account_name"),
        )


@dataclass(frozen=True)
class TelegramTarget:
    """Resolved recipient of a Telegram DM, plus its action buttons."""

    chat_id: str
    member_name: str
    member_role: str | None = None
    links: tuple[tuple[str, str, str, str], ...] = ()


@dataclass(frozen=True)
class EmailTarget:
    """Resolved recipient of an email, plus its action buttons."""

    to_email: str
    member_name: str
    member_role: str | None = None
    links: tuple[tuple[str, str, str, str], ...] = ()


@dataclass(frozen=True)
class NotificationContent:
    """Reusable rendering of a notification's user-facing content.

    The extra fields are the decision context a producer puts in
    ``notif_metadata``: a bill's total, who is being paid, how many people
    must confirm. Email copy uses them so the message explains the decision
    instead of only repeating the one-line title.
    """

    title: str
    message: str
    share_amount: int | None
    bank: BankDetails
    deep_link: str
    cta_label: str
    amount_label: str
    kind: str = ""
    total_amount: int | None = None
    remaining_amount: int | None = None
    counterparty: str | None = None
    required_approvals: int | None = None
    participant_count: int | None = None
    transfer_count: int | None = None
    transfer_content: str | None = None
    transfer_kind: str | None = None
    can_decide: bool = False
    qr_payload: str | None = None

    @property
    def qr_available(self) -> bool:
        return bool(self.qr_payload)

    @classmethod
    def from_notification(
        cls, notification: Notification, *, deep_link: str = ""
    ) -> "NotificationContent":
        metadata = notification.notif_metadata or {}
        amount = metadata.get("share_amount")
        if not isinstance(amount, int):
            amount = metadata.get("amount")
        cta_label, amount_label = _content_labels(notification.type, metadata)
        return cls(
            title=notification.title,
            message=notification.message or "",
            share_amount=amount if isinstance(amount, int) else None,
            bank=BankDetails.from_metadata(metadata),
            deep_link=deep_link,
            cta_label=cta_label,
            amount_label=amount_label,
            kind=notification.type,
            total_amount=_int_or_none(metadata.get("total_amount")),
            remaining_amount=_int_or_none(metadata.get("remaining_amount")),
            counterparty=_content_counterparty(notification.type, metadata),
            required_approvals=_int_or_none(metadata.get("required_approvals")),
            participant_count=_int_or_none(metadata.get("participant_count")),
            transfer_count=_int_or_none(metadata.get("transfer_count")),
            transfer_content=_first_text(metadata, ("transfer_content",)),
            transfer_kind=_first_text(metadata, ("transfer_kind",)),
            can_decide=bool(metadata.get("can_decide")),
            qr_payload=_first_text(metadata, ("qr_payload",)),
        )

    def detail_pairs(self) -> list[tuple[str, str]]:
        """Label/value rows that give the amount its context."""
        return [
            *self._amount_details(),
            *self._counterparty_details(),
            *self._approval_details(),
            *self._settlement_details(),
        ]

    def _amount_details(self) -> list[tuple[str, str]]:
        if self.total_amount is None:
            return []
        return [("Tổng hóa đơn", f"{self.total_amount:,} VND")]

    def _counterparty_details(self) -> list[tuple[str, str]]:
        if self.transfer_kind == "topup":
            label = "Người nộp"
        else:
            label = _COUNTERPARTY_LABELS.get(self.kind, "")
        if not label or not self.counterparty:
            return []
        return [(label, self.counterparty)]

    def _approval_details(self) -> list[tuple[str, str]]:
        if not (self.required_approvals and self.participant_count):
            return []
        return [
            (
                "Số người xác nhận",
                f"{self.required_approvals}/{self.participant_count} người",
            )
        ]

    def _settlement_details(self) -> list[tuple[str, str]]:
        pairs: list[tuple[str, str]] = []
        # A partial installment closes no transfer; "0 khoản" is noise, and
        # the message already says what arrived and what is left.
        if self.transfer_count:
            pairs.append(("Số khoản nợ", f"{self.transfer_count} khoản"))
        if self.transfer_content:
            pairs.append(("Nội dung chuyển khoản", self.transfer_content))
        return pairs

    def notes(self) -> list[str]:
        """What this message is — and is not — in the decision flow."""
        builder = _NOTE_BUILDERS.get(self.kind)
        return builder(self) if builder else []


def _approval_notes(content: NotificationContent) -> list[str]:
    return [
        "Đây chỉ là bước xác nhận phần chi phí của bạn trong hóa đơn — "
        "không phải yêu cầu tất toán và bạn chưa cần chuyển tiền.",
        _approval_close_note(content),
    ]


def _approval_close_note(content: NotificationContent) -> str:
    if content.required_approvals and content.participant_count:
        return (
            f"Hóa đơn chốt khi đủ {content.required_approvals}/"
            f"{content.participant_count} người xác nhận; quản trị viên có thể "
            "chốt thay khi nhóm bất đồng. Sau đó bạn sẽ nhận thông báo số tiền "
            "cần thanh toán kèm mã QR trong ứng dụng CourtPay."
        )
    return (
        "Sau khi hóa đơn được chốt, bạn sẽ nhận thông báo số tiền cần thanh toán "
        "kèm mã QR trong ứng dụng CourtPay."
    )


def _closed_notes(content: NotificationContent) -> list[str]:
    return [
        _closed_payment_note(content),
        _closed_qr_note(content),
    ]


def _closed_payment_note(content: NotificationContent) -> str:
    recipient = f" cho {content.counterparty}" if content.counterparty else ""
    return f"Hóa đơn đã chốt. Đây là số tiền bạn cần thanh toán{recipient}."


def _closed_qr_note(content: NotificationContent) -> str:
    if content.qr_available:
        return (
            "Mã QR VietQR đính kèm trong email này khi có (nếu ảnh bị chặn, mở "
            "ứng dụng CourtPay để lấy mã) — quét mã hoặc chuyển khoản theo thông "
            "tin bên dưới."
        )
    return "Mở ứng dụng CourtPay để lấy mã QR hoặc xem lại thông tin thanh toán."


def _transfer_notes(content: NotificationContent) -> list[str]:
    if content.transfer_kind == "topup":
        if content.can_decide:
            return [
                "Đây là khoản nộp vào nhóm đang chờ bạn xác nhận. Chỉ xác nhận "
                "sau khi tiền đã vào tài khoản nhận."
            ]
        return [
            "Đây là khoản nộp vào nhóm đang chờ quản trị viên xác nhận. Bạn "
            "không cần làm gì; số dư sẽ cập nhật sau khi quản trị viên xác nhận."
        ]
    return [
        "Đây là xác nhận bạn đã nhận được tiền — không phải yêu cầu tất toán. "
        "Chỉ xác nhận sau khi tiền đã vào tài khoản của bạn."
    ]


def _settlement_notes(content: NotificationContent) -> list[str]:
    sender = f" từ {content.counterparty}" if content.counterparty else ""
    notes = [
        f"Đây là yêu cầu tất toán{sender} — không phải thông báo nợ mới. "
        "Chỉ xác nhận khi bạn đã nhận đủ tiền."
    ]
    if content.transfer_count:
        notes.append(
            f"Xác nhận sẽ ghi nhận thanh toán cho {content.transfer_count} khoản "
            "nợ trong lần tất toán này."
        )
    return notes


def _settlement_confirmed_notes(content: NotificationContent) -> list[str]:
    # FIFO can close some transfers while the batch still owes money: the
    # "nothing left to do" line is only true when the remainder is zero.
    if content.remaining_amount:
        return [
            f"Lần tất toán này chưa xong: còn {content.remaining_amount:,} VND — "
            "mở CourtPay để thanh toán phần còn lại."
        ]
    return [
        "Khoản nợ trong lần tất toán này đã được ghi nhận thanh toán. "
        "Bạn không cần làm gì thêm."
    ]


def _settlement_received_notes(content: NotificationContent) -> list[str]:
    # The receiver collects the rest, so the debtor's "pay the remainder"
    # wording would point the wrong person at the wrong action.
    if content.remaining_amount:
        return [
            f"Còn {content.remaining_amount:,} VND chưa thanh toán trong lần "
            "tất toán này — chưa cần xác nhận gì thêm."
        ]
    return [
        "Khoản nợ trong lần tất toán này đã được ghi nhận thanh toán. "
        "Không cần xác nhận thêm."
    ]


def _payment_request_notes(content: NotificationContent) -> list[str]:
    """The debtor's copy: a QR to scan, not a decision to make."""
    sender = f" từ {content.counterparty}" if content.counterparty else ""
    return [
        f"Đây là yêu cầu thanh toán{sender} cho một lần tất toán — "
        "không phải khoản nợ mới và bạn không cần xác nhận gì trong email này.",
        _closed_qr_note(content),
        "Người nhận xác nhận khi tiền vào tài khoản; nếu bạn đã chuyển khoản, "
        "hãy bỏ qua email này.",
    ]


def _event_notes(content: NotificationContent) -> list[str]:
    """An event message is an invitation, never a bill."""
    return [
        "Đây là lời mời tham gia sự kiện — không phải yêu cầu thanh toán.",
        "Khi sự kiện được chuyển thành khoản chi, những người đã điểm danh sẽ "
        "nhận thông báo riêng.",
    ]


def _event_cta(metadata: dict) -> str:
    """RSVP is only open while the event is; a closed one links to the detail."""
    if metadata.get("event_status") == "open":
        return "Mở CourtPay để xem và điểm danh"
    return "Mở CourtPay để xem chi tiết sự kiện"


_NOTE_BUILDERS = {
    "cash_out_approval": _approval_notes,
    "cash_out_closed": _closed_notes,
    "transfer_approval": _transfer_notes,
    "transfer_topup_submitted": _transfer_notes,
    "settlement_created": _settlement_notes,
    "settlement_payment_requested": _payment_request_notes,
    "settlement_confirmed": _settlement_confirmed_notes,
    "settlement_received": _settlement_received_notes,
    "event_created": _event_notes,
    "event_reminder": _event_notes,
}


def _content_labels(notification_type: str, metadata: dict) -> tuple[str, str]:
    if is_topup(metadata):
        cta = (
            "Mở CourtPay để xác nhận"
            if metadata.get("can_decide")
            else "Mở CourtPay để xem"
        )
        return cta, "Số tiền khoản nộp"
    if notification_type in _EVENT_TYPES:
        # An event never carries an amount; an empty label keeps the payment
        # wording out even if a producer ever adds one by mistake.
        return _event_cta(metadata), ""
    return (
        _CTA_LABELS.get(notification_type, _CTA_LABELS["default"]),
        _AMOUNT_LABELS.get(notification_type, "Số tiền cần thanh toán"),
    )


def _content_counterparty(notification_type: str, metadata: dict) -> str | None:
    if is_topup(metadata):
        # The payer's own info row would repeat their name; staff deciding the
        # deposit need to see whose money it is.
        if not metadata.get("can_decide"):
            return None
        return _first_text(metadata, ("depositor_name",))
    return _first_text(metadata, ("payer_name", "sender_name", "from_name"))


def _int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _first_text(metadata: dict, keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


#: Kinds whose email must read as an invitation, not a bill.
_EVENT_TYPES = frozenset({"event_created", "event_reminder"})

#: What the button promises, per notification type. A debt request is not a
#: payment prompt: the receiver has to accept or decline it first.
_CTA_LABELS = {
    "transfer_topup_submitted": "Mở CourtPay để xem",
    "cash_out_approval": "Mở CourtPay để xác nhận",
    "transfer_approval": "Mở CourtPay để xác nhận",
    "settlement_created": "Mở CourtPay để xác nhận",
    "settlement_confirmed": "Mở CourtPay để xem",
    "settlement_received": "Mở CourtPay để xem",
    "settlement_payment_requested": "Mở CourtPay để thanh toán",
    "cash_out_closed": "Mở CourtPay để thanh toán",
    "default": "Thanh toán ngay",
}

#: What the amount tile means for each decision type.
_AMOUNT_LABELS = {
    "transfer_topup_submitted": "Số tiền khoản nộp",
    "cash_out_approval": "Phần của bạn",
    "cash_out_closed": "Số tiền cần thanh toán",
    "transfer_approval": "Số tiền cần xác nhận",
    "settlement_created": "Số tiền tất toán",
    "settlement_confirmed": "Số tiền đã tất toán",
    "settlement_received": "Số tiền đã nhận",
    "settlement_payment_requested": "Số tiền cần trả",
}

#: Who the counterparty is, per type.
_COUNTERPARTY_LABELS = {
    "cash_out_approval": "Người ứng trước",
    "cash_out_closed": "Người nhận tiền",
    "transfer_approval": "Người gửi",
    "settlement_created": "Người tất toán",
    "settlement_received": "Người chuyển",
    "settlement_payment_requested": "Người nhận tiền",
}


ACTION_NOTE = (
    "Nút xác nhận chỉ có hiệu lực 30 ngày. Quá hạn, vui lòng mở ứng dụng "
    "CourtPay để xử lý."
)

#: CID of the inline payment QR part in a closed-cash-out email.
QR_CID = "courtpay-payment-qr"


async def action_links(
    session, notification: Notification
) -> list[tuple[str, str, str, str]]:
    """(label, variant, absolute url, what the button does) per action."""
    if notification.type not in _ACTION_TYPES:
        return []
    from courtpay.services.notifications.actions import store

    rows = await store.link_rows(session, notification)
    if not rows or not settings.FRONTEND_URL:
        return []
    base = settings.FRONTEND_URL.rstrip("/")
    metadata = notification.notif_metadata
    return [
        (
            label,
            variant,
            f"{base}/act/{token}",
            description_for(notification.type, action_id, metadata),
        )
        for action_id, label, variant, token in rows
    ]


def audience_link(notification: Notification, role: str | None) -> str:
    """The destination for this recipient: management app for staff, portal otherwise."""
    from courtpay.shared.roles import is_staff

    links = (notification.notif_metadata or {}).get("links") or {}
    path = links.get("app" if is_staff(role) else "share") or ""
    if not path or not settings.FRONTEND_URL:
        return ""
    if path.startswith(("http://", "https://")):
        return path
    return f"{settings.FRONTEND_URL}{path if path.startswith('/') else '/' + path}"


def _telegram_amount_line(content: NotificationContent) -> str:
    """The Telegram share-amount line (empty when there is no amount)."""
    if content.share_amount is None:
        return ""
    return f"\n💰 Số tiền: <b>{content.share_amount:,} VND</b>"


def _telegram_bank_detail_line(content: NotificationContent) -> str:
    """The Telegram bank-details line (empty when no bank is shown)."""
    if not content.bank.display_name:
        return ""
    # Bank config is user-editable and Telegram renders this as HTML.
    return (
        f"\n🏦 {html.escape(content.bank.display_name)} • "
        f"{html.escape(content.bank.bank_bin or '')} • "
        f"{html.escape(content.bank.bank_account_number or '')} • "
        f"{html.escape(content.bank.bank_account_name or '')}"
    )


def _telegram_deep_link_line(content: NotificationContent) -> str:
    """The Telegram deep-link line (empty when there is no deep link)."""
    if not content.deep_link:
        return ""
    # Only our own tags stay live: the href and the label are escaped so a
    # crafted title/name cannot inject a phishing link into the markup.
    return (
        f'\n👉 <a href="{html.escape(content.deep_link, quote=True)}">'
        f"{html.escape(content.cta_label)}</a>"
    )


def _email_plain_amount_line(content: NotificationContent) -> str:
    """The plain-text share-amount line (empty when there is no amount)."""
    if content.share_amount is None:
        return ""
    return f"{content.amount_label}: {content.share_amount:,} VND\n"


def _email_plain_bank_line(content: NotificationContent) -> str:
    """The plain-text bank-details line (empty when no bank is shown)."""
    if not content.bank.display_name:
        return ""
    return (
        f"Ngân hàng: {content.bank.display_name} "
        f"({content.bank.bank_bin or ''}) - "
        f"STK {content.bank.bank_account_number or ''} - "
        f"{content.bank.bank_account_name or ''}\n"
    )


def _email_plain_pay_line(content: NotificationContent) -> str:
    """The plain-text payment link line (empty when there is no deep link)."""
    if not content.deep_link:
        return ""
    return f"{content.cta_label}: {content.deep_link}\n"


def _email_bank_rows(content: NotificationContent) -> list[tuple[str, str]]:
    """Bank label/value pairs for the HTML body (empty when no bank is shown)."""
    bank = content.bank
    if not bank.display_name:
        return []
    rows: list[tuple[str, str]] = [("Ngân hàng", bank.display_name)]
    if bank.bank_bin:
        rows.append(("Mã BIN", bank.bank_bin))
    if bank.bank_account_number:
        rows.append(("Số tài khoản", bank.bank_account_number))
    if bank.bank_account_name:
        rows.append(("Chủ tài khoản", bank.bank_account_name))
    return rows


def _email_header_pieces(member_name: str, content: NotificationContent) -> list[str]:
    """Greeting, message and the amount tile."""
    pieces = [tpl.paragraph(f"Xin chào {tpl.escape(member_name)},")]
    if content.message:
        pieces.append(tpl.paragraph(tpl.escape(content.message)))
    if content.share_amount is not None:
        pieces.append(tpl.amount_block(content.amount_label, content.share_amount))
    return pieces


def _email_context_pieces(content: NotificationContent) -> list[str]:
    """The decision-scope note and the bill/transfer details."""
    pieces: list[str] = []
    notes = content.notes()
    if notes:
        pieces.append(tpl.note_box([tpl.escape(note) for note in notes]))
    detail_rows = content.detail_pairs() + _email_bank_rows(content)
    if detail_rows:
        pieces.append(tpl.detail_rows(detail_rows))
    return pieces


def _email_qr_pieces(content: NotificationContent, qr_cid: str | None) -> list[str]:
    if not (qr_cid and content.qr_payload):
        return []
    return [
        tpl.qr_image(
            f"cid:{qr_cid}",
            "Quét mã bằng ứng dụng ngân hàng để chuyển đúng số tiền và nội dung.",
        )
    ]


def _email_action_guide_pieces(
    links: list[tuple[str, str, str, str]] | None,
) -> list[str]:
    """What each decision button will do, before the user clicks it."""
    rows = [
        (label, description)
        for label, _variant, _url, description in (links or [])
        if description
    ]
    return [tpl.action_guide(rows)] if rows else []


def _plain_action_guide(links: list[tuple[str, str, str, str]] | None) -> str:
    """The same explanations for the text/plain alternative."""
    lines = [
        f"{label}: {description}\n"
        for label, _variant, _url, description in (links or [])
        if description
    ]
    return "".join(lines) + ("\n" if lines else "")


def _email_action_pieces(
    content: NotificationContent, links: list[tuple[str, str, str, str]] | None
) -> list[str]:
    """Decision buttons, the 30-day note and the deep-link fallback."""
    pieces = [*_email_action_guide_pieces(links)]
    if links:
        buttons = "".join(
            tpl.cta_variant(url, label, variant)
            for label, variant, url, _description in links
        )
        pieces.append(f'<div style="text-align:center;margin:0 0 10px">{buttons}</div>')
        pieces.append(tpl.muted(ACTION_NOTE))
    if content.deep_link:
        # With decision buttons the extra CTA is a second primary button for
        # the same job; the fallback URL is what a broken client needs.
        if not links:
            pieces.append(tpl.cta(content.deep_link, content.cta_label))
        pieces.append(
            tpl.muted("Nếu nút không mở được, dán đường dẫn sau vào trình duyệt:")
        )
        pieces.append(tpl.fallback_link(content.deep_link))
    return pieces


class NotificationDispatcher(ABC):
    """Base dispatcher — every channel implementation inherits this.

    Two phases, because the worker runs them differently:

    * :meth:`prepare` may query the database. The worker calls it for every
      channel of a row **serially** — one ``AsyncSession`` cannot be used from
      two coroutines at once.
    * :meth:`deliver` performs the transport and **must not touch the
      database**. The worker runs those calls in parallel across channels.

    :meth:`dispatch` is the convenience path (prepare then deliver) for
    callers that handle a single channel at a time.
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def dispatch(self, notification: Notification) -> None:
        """Prepare and deliver in one call. Raise on failure."""
        prepared = await self.prepare(notification)
        await self.deliver(notification, prepared)

    async def prepare(self, notification: Notification) -> object:
        """Resolve what the send needs, DB lookups included."""
        return None

    @abstractmethod
    async def deliver(self, notification: Notification, prepared: object) -> None:
        """Perform the transport. Raise on failure. No database access."""


class InAppDispatcher(NotificationDispatcher):
    """No-op — the row was already inserted by NotificationOutbox.enqueue."""

    async def deliver(self, notification: Notification, prepared: object) -> None:
        return None


class ExternalMemberDispatcher(NotificationDispatcher, ABC):
    """Shared resolution for channels that target a real user (telegram, email).

    ``prepare`` loads the member (and its linked user) and hands the resolved
    recipient to ``deliver``.
    """

    async def prepare(self, notification: Notification) -> TenantMember:
        # Subclass preflight first (token, SMTP) — surfaces config errors
        # before we bother loading member.
        await self.preflight(notification)
        if notification.member_id is None:
            raise RuntimeError("notification has no member_id")
        return await self._resolve_member(notification.member_id)

    async def preflight(self, notification: Notification) -> None:
        """Override to validate channel config (token, SMTP) before resolving."""

    async def _resolve_member(self, member_id: uuid_pkg.UUID) -> TenantMember:  # type: ignore[name-defined]
        member_stmt = select(TenantMember).where(TenantMember.id == member_id)
        member = (await self.session.execute(member_stmt)).scalar_one_or_none()
        if not member or not member.user_id:
            raise RuntimeError(f"member {member_id} has no linked user")
        return member


# Late import to keep type hints isolated.
import uuid as uuid_pkg  # noqa: E402  (placed after class for readability)


def _inline_buttons(links: list[tuple[str, str, str, str]]) -> dict | None:
    """Telegram inline keyboard: one URL button per action."""
    if not links:
        return None
    return {
        "inline_keyboard": [
            [{"text": label, "url": url}]
            for label, _variant, url, _description in links
        ]
    }


def _telegram_action_guide(links: list[tuple[str, str, str, str]]) -> str:
    """One line per button saying what pressing it will do."""
    lines = [
        f"• <b>{html.escape(label)}</b>: {html.escape(description)}"
        for label, _variant, _url, description in links
        if description
    ]
    return "\n".join(lines)


class TelegramDispatcher(ExternalMemberDispatcher):
    """Sends a Telegram direct message for one notification row."""

    async def preflight(self, notification: Notification) -> None:
        if not settings.TELEGRAM_BOT_TOKEN:
            raise RuntimeError("TELEGRAM_BOT_TOKEN not configured")

    async def prepare(self, notification: Notification) -> "TelegramTarget":
        member = await super().prepare(notification)
        # A user may have several Telegram links (one Telegram account each).
        # Resolve to one private chat instead of treating the set as one row.
        from courtpay.services.notifications.preferences import (
            resolve_private_telegram_link,
        )

        link = await resolve_private_telegram_link(self.session, member.user_id)
        if not link or not link.telegram_chat_id:
            raise RuntimeError(
                f"user {member.user_id} has no private telegram link; "
                "group chat links are not used"
            )
        chat_id = str(link.telegram_chat_id)
        return TelegramTarget(
            chat_id=chat_id,
            member_name=member.name,
            member_role=member.role,
            links=tuple(await action_links(self.session, notification)),
        )

    async def deliver(self, notification: Notification, prepared: object) -> None:
        target = cast(TelegramTarget, prepared)
        content = NotificationContent.from_notification(
            notification, deep_link=audience_link(notification, target.member_role)
        )
        text = self._render_text(content, target.member_name)
        links = list(target.links)
        guide = _telegram_action_guide(links)
        if guide:
            text = f"{text}\n\n{guide}"
        if links:
            text = f"{text}\n\n{html.escape(ACTION_NOTE)}"
        await self._send(text, target.chat_id, _inline_buttons(links))

    @staticmethod
    def _render_text(content: NotificationContent, member_name: str) -> str:
        """Render the HTML Telegram DM.

        Every interpolated value is user-controlled (member names, expense
        titles, transfer descriptions) while the message is sent with
        ``parse_mode=HTML``. Unescaped, a member could inject ``<a href>``
        markup into another member's DM — escaped, only our own tags render.
        """
        bank_line = _telegram_amount_line(content) + _telegram_bank_detail_line(content)
        deep_link = _telegram_deep_link_line(content)
        return (
            f"<b>🔔 {html.escape(content.title)}</b>\n\n"
            f"Chào {html.escape(member_name)}, {html.escape(content.message)}"
            f"{bank_line}{deep_link}"
        )

    @staticmethod
    async def _send(text: str, chat_id: str, reply_markup: dict | None = None) -> None:
        url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
        payload: dict = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, json=payload)
        if response.status_code != 200:
            raise RuntimeError(
                f"Telegram API returned {response.status_code}: {response.text}"
            )


class EmailDispatcher(ExternalMemberDispatcher):
    """Sends an SMTP email for one notification row."""

    async def preflight(self, notification: Notification) -> None:
        if not settings.EMAIL_ENABLED or not settings.SMTP_HOST:
            raise RuntimeError("email disabled or SMTP_HOST not configured")

    async def prepare(self, notification: Notification) -> "EmailTarget":
        member = await super().prepare(notification)
        user = await self.session.get(User, member.user_id)
        if user is None or not user.email:
            raise RuntimeError(f"user {member.user_id} has no email")
        return EmailTarget(
            to_email=user.email,
            member_name=member.name,
            member_role=member.role,
            links=tuple(await action_links(self.session, notification)),
        )

    async def deliver(self, notification: Notification, prepared: object) -> None:
        target = cast(EmailTarget, prepared)
        content = NotificationContent.from_notification(
            notification, deep_link=audience_link(notification, target.member_role)
        )
        msg = self._build_message(
            target.to_email, target.member_name, content, list(target.links)
        )
        try:
            await asyncio.to_thread(self._send_sync, msg)
        except Exception as exc:
            raise RuntimeError(f"SMTP send failed: {exc}") from exc

    @staticmethod
    def _qr_png(payload: str) -> bytes:
        """The payment payload as a PNG, small enough to inline in an email."""
        import io

        import segno

        buffer = io.BytesIO()
        segno.make(payload, error="m", micro=False).save(
            buffer, kind="png", scale=8, border=2
        )
        return buffer.getvalue()

    @staticmethod
    def _build_message(
        to_email: str,
        member_name: str,
        content: NotificationContent,
        links: list[tuple[str, str, str, str]] | None = None,
    ) -> EmailMessage:
        m = EmailMessage()
        m["Subject"] = content.title.replace("\r", " ").replace("\n", " ")
        m["From"] = settings.EMAIL_FROM
        m["To"] = to_email
        m.set_content(EmailDispatcher._render_plain(member_name, content, links))
        qr_cid = None
        qr_png = None
        if content.qr_payload:
            try:
                qr_png = EmailDispatcher._qr_png(content.qr_payload)
                qr_cid = QR_CID
            except Exception as exc:  # a broken QR must not block the notice
                logger.warning("Could not render the payment QR: %s", exc)
        m.add_alternative(
            EmailDispatcher._render_html(member_name, content, links, qr_cid=qr_cid),
            subtype="html",
        )
        if qr_png is not None:
            m.get_payload()[1].add_related(
                qr_png,
                maintype="image",
                subtype="png",
                cid=f"<{QR_CID}>",
                disposition="inline",
                filename="courtpay-qr.png",
            )
        tpl.add_logo(m)
        return m

    @staticmethod
    def _render_plain(
        member_name: str,
        content: NotificationContent,
        links: list[tuple[str, str, str, str]] | None = None,
    ) -> str:
        amount_block = _email_plain_amount_line(content)
        bank_line = _email_plain_bank_line(content)
        detail_block = "".join(
            f"{label}: {value}\n" for label, value in content.detail_pairs()
        )
        notes = content.notes()
        note_block = ""
        if notes:
            # The message block already ends with a blank line; only an amount
            # line needs its own separator before the notes start.
            separator = "\n" if amount_block else ""
            note_block = separator + "\n".join(notes) + "\n"
        pay_line = _email_plain_pay_line(content)
        action_block = _plain_action_guide(links)
        if links:
            action_block += "".join(
                f"{label}: {url}\n" for label, _variant, url, _description in links
            )
            action_block += f"\n{ACTION_NOTE}\n"
        return (
            f"Xin chào {member_name},\n\n{content.message}\n\n{amount_block}"
            f"{note_block}{detail_block}{bank_line}{pay_line}{action_block}"
        )

    @staticmethod
    def _render_html(
        member_name: str,
        content: NotificationContent,
        links: list[tuple[str, str, str, str]] | None = None,
        qr_cid: str | None = None,
    ) -> str:
        """The HTML alternative, wrapped in the shared CourtPay chrome."""
        pieces = [
            *_email_header_pieces(member_name, content),
            *_email_context_pieces(content),
            *_email_qr_pieces(content, qr_cid),
            *_email_action_pieces(content, links),
        ]
        # The chip above the title says what kind of message this is: an
        # event invite must not read as a payment notice.
        tag = "Sự kiện" if content.kind in _EVENT_TYPES else "Thông báo"
        return tpl.layout(
            preheader=content.message or content.title,
            tag=tag,
            title=content.title,
            body_html="".join(pieces),
            footer_note=(
                "Bạn nhận email này vì có cập nhật mới trong nhóm của bạn "
                "trên CourtPay."
            ),
        )

    @staticmethod
    def _send_sync(message: EmailMessage) -> None:
        send_email_blocking(message)
