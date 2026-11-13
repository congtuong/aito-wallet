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
from courtpay.models.agents import TelegramLink
from courtpay.models.notification import Notification
from courtpay.models.tenant_member import TenantMember
from courtpay.models.user import User
from courtpay.shared import email_templates as tpl
from courtpay.services.notifications.actions.specs import ACTION_SPECS as _ACTION_TYPES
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
    """Resolved recipient of a Telegram DM."""

    chat_id: str
    member_name: str
    member_role: str | None = None


@dataclass(frozen=True)
class EmailTarget:
    """Resolved recipient of an email."""

    to_email: str
    member_name: str
    member_role: str | None = None


@dataclass(frozen=True)
class NotificationContent:
    """Reusable rendering of a notification's user-facing content."""

    title: str
    message: str
    share_amount: int | None
    bank: BankDetails
    deep_link: str
    cta_label: str
    amount_label: str

    @classmethod
    def from_notification(
        cls, notification: Notification, *, deep_link: str = ""
    ) -> "NotificationContent":
        metadata = notification.notif_metadata or {}
        share_amount = metadata.get("share_amount")
        is_approval = notification.type == "cash_out_approval"
        return cls(
            title=notification.title,
            message=notification.message or "",
            share_amount=share_amount if isinstance(share_amount, int) else None,
            bank=BankDetails.from_metadata(metadata),
            deep_link=deep_link,
            cta_label=_CTA_LABELS.get(notification.type, _CTA_LABELS["default"]),
            amount_label="Phần của bạn" if is_approval else "Số tiền cần thanh toán",
        )


#: What the button promises, per notification type. A debt request is not a
#: payment prompt: the receiver has to accept or decline it first.
_CTA_LABELS = {
    "cash_out_approval": "Mở CourtPay để xác nhận",
    "default": "Thanh toán ngay",
}


ACTION_NOTE = (
    "Nút xác nhận chỉ có hiệu lực 30 ngày. Quá hạn, vui lòng mở ứng dụng "
    "CourtPay để xử lý."
)


async def action_links(
    session, notification: Notification
) -> list[tuple[str, str, str]]:
    """(label, variant, absolute url) for each usable action button."""
    if notification.type not in _ACTION_TYPES:
        return []
    from courtpay.services.notifications.actions import store

    rows = await store.link_rows(session, notification)
    if not rows or not settings.FRONTEND_URL:
        return []
    base = settings.FRONTEND_URL.rstrip("/")
    return [(label, variant, f"{base}/act/{token}") for label, variant, token in rows]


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


def _inline_buttons(links: list[tuple[str, str, str]]) -> dict | None:
    """Telegram inline keyboard: one URL button per action."""
    if not links:
        return None
    return {
        "inline_keyboard": [
            [{"text": label, "url": url}] for label, _variant, url in links
        ]
    }


class TelegramDispatcher(ExternalMemberDispatcher):
    """Sends a Telegram direct message for one notification row."""

    async def preflight(self, notification: Notification) -> None:
        if not settings.TELEGRAM_BOT_TOKEN:
            raise RuntimeError("TELEGRAM_BOT_TOKEN not configured")

    async def prepare(self, notification: Notification) -> "TelegramTarget":
        member = await super().prepare(notification)
        link_stmt = select(TelegramLink).where(TelegramLink.user_id == member.user_id)
        link = (await self.session.execute(link_stmt)).scalar_one_or_none()
        if not link or not link.telegram_chat_id:
            raise RuntimeError(f"user {member.user_id} has no telegram link")
        chat_id = str(link.telegram_chat_id)
        # Group ids are negative. A link stored from a group chat would put
        # this member's debt messages in front of the whole group; refuse it
        # and let the member relink in a private chat.
        if chat_id.startswith("-"):
            raise RuntimeError(
                f"telegram link for user {member.user_id} points at a group chat"
            )
        return TelegramTarget(
            chat_id=chat_id, member_name=member.name, member_role=member.role
        )

    async def deliver(self, notification: Notification, prepared: object) -> None:
        target = cast(TelegramTarget, prepared)
        content = NotificationContent.from_notification(
            notification, deep_link=audience_link(notification, target.member_role)
        )
        text = self._render_text(content, target.member_name)
        links = await action_links(self.session, notification)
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
            to_email=user.email, member_name=member.name, member_role=member.role
        )

    async def deliver(self, notification: Notification, prepared: object) -> None:
        target = cast(EmailTarget, prepared)
        content = NotificationContent.from_notification(
            notification, deep_link=audience_link(notification, target.member_role)
        )
        links = await action_links(self.session, notification)
        msg = self._build_message(target.to_email, target.member_name, content, links)
        try:
            await asyncio.to_thread(self._send_sync, msg)
        except Exception as exc:
            raise RuntimeError(f"SMTP send failed: {exc}") from exc

    @staticmethod
    def _build_message(
        to_email: str,
        member_name: str,
        content: NotificationContent,
        links: list[tuple[str, str, str]] | None = None,
    ) -> EmailMessage:
        m = EmailMessage()
        m["Subject"] = content.title
        m["From"] = settings.EMAIL_FROM
        m["To"] = to_email
        m.set_content(EmailDispatcher._render_plain(member_name, content, links))
        m.add_alternative(
            EmailDispatcher._render_html(member_name, content, links), subtype="html"
        )
        return m

    @staticmethod
    def _render_plain(
        member_name: str,
        content: NotificationContent,
        links: list[tuple[str, str, str]] | None = None,
    ) -> str:
        share_block = _email_plain_amount_line(content) + _email_plain_bank_line(
            content
        )
        pay_line = _email_plain_pay_line(content)
        action_block = ""
        if links:
            action_block = "".join(
                f"{label}: {url}\n" for label, _variant, url in links
            )
            action_block += f"\n{ACTION_NOTE}\n"
        return (
            f"Xin chào {member_name},\n\n{content.message}\n\n{share_block}"
            f"{pay_line}{action_block}"
        )

    @staticmethod
    def _render_html(
        member_name: str,
        content: NotificationContent,
        links: list[tuple[str, str, str]] | None = None,
    ) -> str:
        """The HTML alternative, wrapped in the shared CourtPay chrome."""
        pieces = [tpl.paragraph(f"Xin chào {tpl.escape(member_name)},")]
        if content.message:
            pieces.append(tpl.paragraph(tpl.escape(content.message)))
        if content.share_amount is not None:
            pieces.append(tpl.amount_block(content.amount_label, content.share_amount))
        bank_rows = _email_bank_rows(content)
        if bank_rows:
            pieces.append(tpl.detail_rows(bank_rows))
        if links:
            pieces.append(
                "".join(
                    tpl.cta_variant(url, label, variant)
                    for label, variant, url in links
                )
            )
            pieces.append(tpl.muted(ACTION_NOTE))
        if content.deep_link:
            pieces.append(tpl.cta(content.deep_link, content.cta_label))
            pieces.append(
                tpl.muted("Nếu nút không mở được, dán đường dẫn sau vào trình duyệt:")
            )
            pieces.append(tpl.fallback_link(content.deep_link))
        return tpl.layout(
            preheader=content.message or content.title,
            tag="Thông báo",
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
