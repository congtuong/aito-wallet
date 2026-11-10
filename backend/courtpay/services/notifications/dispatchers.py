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

import asyncio
import logging
from abc import ABC, abstractmethod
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
        cls, notification: Notification, *, deep_link_path: str
    ) -> "NotificationContent":
        metadata = notification.notif_metadata or {}
        # Domain-specific paths win over the generic channel default. The
        # approval notification points at the pending-expense list, not the
        # debt-settlement screen.
        path = metadata.get("deep_link_path") or deep_link_path
        deep_link = ""
        if settings.FRONTEND_URL:
            deep_link = f"{settings.FRONTEND_URL}/t/{notification.tenant_id}{path}"
        share_amount = metadata.get("share_amount")
        is_approval = notification.type == "cash_out_approval"
        return cls(
            title=notification.title,
            message=notification.message or "",
            share_amount=share_amount if isinstance(share_amount, int) else None,
            bank=BankDetails.from_metadata(metadata),
            deep_link=deep_link,
            cta_label="Mở CourtPay để xác nhận" if is_approval else "Thanh toán ngay",
            amount_label="Phần của bạn" if is_approval else "Số tiền cần thanh toán",
        )


def _telegram_amount_line(content: NotificationContent) -> str:
    """The Telegram share-amount line (empty when there is no amount)."""
    if content.share_amount is None:
        return ""
    return f"\n💰 Số tiền: <b>{content.share_amount:,} VND</b>"


def _telegram_bank_detail_line(content: NotificationContent) -> str:
    """The Telegram bank-details line (empty when no bank is shown)."""
    if not content.bank.display_name:
        return ""
    return (
        f"\n🏦 {content.bank.display_name} • {content.bank.bank_bin or ''} • "
        f"{content.bank.bank_account_number or ''} • "
        f"{content.bank.bank_account_name or ''}"
    )


def _telegram_deep_link_line(content: NotificationContent) -> str:
    """The Telegram deep-link line (empty when there is no deep link)."""
    if not content.deep_link:
        return ""
    return f'\n👉 <a href="{content.deep_link}">{content.cta_label}</a>'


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
    """Base dispatcher — every channel implementation inherits this."""

    def __init__(self, session: AsyncSession):
        self.session = session

    @abstractmethod
    async def dispatch(self, notification: Notification) -> None:
        """Send the notification. Raise on failure."""


class InAppDispatcher(NotificationDispatcher):
    """No-op — the row was already inserted by NotificationOutbox.enqueue."""

    async def dispatch(self, notification: Notification) -> None:
        return None


class ExternalMemberDispatcher(NotificationDispatcher, ABC):
    """Shared resolution for channels that target a real user (telegram, email).

    Subclasses override :meth:`send_to_user` after :meth:`resolve_member`
    has populated the recipient context.
    """

    async def dispatch(self, notification: Notification) -> None:
        # Subclass preflight first (token, SMTP) — surfaces config errors
        # before we bother loading member.
        await self.preflight(notification)
        if notification.member_id is None:
            raise RuntimeError("notification has no member_id")
        member = await self._resolve_member(notification.member_id)
        await self.send_to_user(notification, member)

    async def preflight(self, notification: Notification) -> None:
        """Override to validate channel config (token, SMTP) before resolving."""

    @abstractmethod
    async def send_to_user(
        self, notification: Notification, member: TenantMember
    ) -> None:
        """Deliver the notification to the resolved member."""

    async def _resolve_member(self, member_id: uuid_pkg.UUID) -> TenantMember:  # type: ignore[name-defined]
        member_stmt = select(TenantMember).where(TenantMember.id == member_id)
        member = (await self.session.execute(member_stmt)).scalar_one_or_none()
        if not member or not member.user_id:
            raise RuntimeError(f"member {member_id} has no linked user")
        return member


# Late import to keep type hints isolated.
import uuid as uuid_pkg  # noqa: E402  (placed after class for readability)


class TelegramDispatcher(ExternalMemberDispatcher):
    """Sends a Telegram direct message for one notification row."""

    async def preflight(self, notification: Notification) -> None:
        if not settings.TELEGRAM_BOT_TOKEN:
            raise RuntimeError("TELEGRAM_BOT_TOKEN not configured")

    async def send_to_user(
        self, notification: Notification, member: TenantMember
    ) -> None:
        link_stmt = select(TelegramLink).where(TelegramLink.user_id == member.user_id)
        link = (await self.session.execute(link_stmt)).scalar_one_or_none()
        if not link or not link.telegram_chat_id:
            raise RuntimeError(f"user {member.user_id} has no telegram link")

        content = NotificationContent.from_notification(
            notification, deep_link_path="/debts"
        )
        text = self._render_text(content, member.name)
        await self._send(text, link.telegram_chat_id)

    @staticmethod
    def _render_text(content: NotificationContent, member_name: str) -> str:
        bank_line = _telegram_amount_line(content) + _telegram_bank_detail_line(content)
        deep_link = _telegram_deep_link_line(content)
        return (
            f"<b>🔔 {content.title}</b>\n\n"
            f"Chào {member_name}, {content.message}{bank_line}{deep_link}"
        )

    @staticmethod
    async def _send(text: str, chat_id: str) -> None:
        url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                url, json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
            )
        if response.status_code != 200:
            raise RuntimeError(
                f"Telegram API returned {response.status_code}: {response.text}"
            )


class EmailDispatcher(ExternalMemberDispatcher):
    """Sends an SMTP email for one notification row."""

    async def preflight(self, notification: Notification) -> None:
        if not settings.EMAIL_ENABLED or not settings.SMTP_HOST:
            raise RuntimeError("email disabled or SMTP_HOST not configured")

    async def send_to_user(
        self, notification: Notification, member: TenantMember
    ) -> None:
        user = await self.session.get(User, member.user_id)
        if user is None or not user.email:
            raise RuntimeError(f"user {member.user_id} has no email")

        content = NotificationContent.from_notification(
            notification, deep_link_path="/debts"
        )
        msg = self._build_message(user.email, member.name, content)
        try:
            await asyncio.to_thread(self._send_sync, msg)
        except Exception as exc:
            raise RuntimeError(f"SMTP send failed: {exc}") from exc

    @staticmethod
    def _build_message(
        to_email: str, member_name: str, content: NotificationContent
    ) -> EmailMessage:
        m = EmailMessage()
        m["Subject"] = content.title
        m["From"] = settings.EMAIL_FROM
        m["To"] = to_email
        m.set_content(EmailDispatcher._render_plain(member_name, content))
        m.add_alternative(
            EmailDispatcher._render_html(member_name, content), subtype="html"
        )
        return m

    @staticmethod
    def _render_plain(member_name: str, content: NotificationContent) -> str:
        share_block = _email_plain_amount_line(content) + _email_plain_bank_line(
            content
        )
        pay_line = _email_plain_pay_line(content)
        return (
            f"Xin chào {member_name},\n\n{content.message}\n\n{share_block}{pay_line}"
        )

    @staticmethod
    def _render_html(member_name: str, content: NotificationContent) -> str:
        """The HTML alternative, wrapped in the shared CourtPay chrome."""
        pieces = [tpl.paragraph(f"Xin chào {tpl.escape(member_name)},")]
        if content.message:
            pieces.append(tpl.paragraph(tpl.escape(content.message)))
        if content.share_amount is not None:
            pieces.append(
                tpl.amount_block(content.amount_label, content.share_amount)
            )
        bank_rows = _email_bank_rows(content)
        if bank_rows:
            pieces.append(tpl.detail_rows(bank_rows))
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
