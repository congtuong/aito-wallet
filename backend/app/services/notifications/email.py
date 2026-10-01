"""Email notification channel.

Sends transactional email via SMTP. Uses asyncio.to_thread to avoid blocking
the event loop on the sync smtplib call.

Mirrors the existing TelegramChannel pattern:
- AsyncSession in constructor
- send() returns None for skip / failure paths
- Logs warnings on missing config, errors on send failures
- Never raises — composite callers depend on this
"""

from __future__ import annotations

import asyncio
import html
import logging
import smtplib
import uuid
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.tenant_member import TenantMember
from app.models.user import User
from app.services.notifications.protocols import NotificationChannel

logger = logging.getLogger(__name__)


class EmailChannel(NotificationChannel):
    """SMTP-based email notification channel."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def send(
        self,
        member_id: uuid.UUID,
        title: str,
        message: str,
        tenant_id: uuid.UUID,
        type: str,
        notif_metadata: dict | None = None,
    ) -> uuid.UUID | None:
        """Resolve user email and send via SMTP. Always returns None."""
        if not settings.EMAIL_ENABLED or not settings.SMTP_HOST:
            logger.warning(
                "Email disabled or SMTP_HOST not configured, skipping email to member %s",
                member_id,
            )
            return None

        stmt = select(TenantMember).where(TenantMember.id == member_id)
        member = (await self.session.execute(stmt)).scalar_one_or_none()
        if not member or not member.user_id:
            logger.warning(
                "Member %s missing or has no linked user, skipping email",
                member_id,
            )
            return None

        user = await self.session.get(User, member.user_id)
        if not user or not user.email:
            logger.warning(
                "User %s has no email, skipping email to member %s",
                member.user_id,
                member_id,
            )
            return None

        email_msg = self._build_message(
            to_email=user.email,
            member_name=member.name,
            title=title,
            message=message,
            tenant_id=tenant_id,
            notif_metadata=notif_metadata,
        )
        try:
            await asyncio.to_thread(self._send_sync, email_msg)
        except Exception as exc:
            logger.error(
                "Email send failed for member %s: %s",
                member_id,
                exc,
                exc_info=True,
            )
        return None

    def _build_message(
        self,
        *,
        to_email: str,
        member_name: str,
        title: str,
        message: str,
        tenant_id: uuid.UUID,
        notif_metadata: dict | None = None,
    ) -> EmailMessage:
        """Compose plain + HTML multipart email.

        When notif_metadata carries bill-share details (share_amount, qr_payload,
        bank_details), append them as a clearly labeled block + frontend
        settle link.
        """
        m = EmailMessage()
        m["Subject"] = title
        m["From"] = settings.EMAIL_FROM
        m["To"] = to_email

        debts_url = f"{settings.FRONTEND_URL}/t/{tenant_id}/debts"

        share_block = ""
        if notif_metadata:
            share_amount = notif_metadata.get("share_amount")
            bank_details = notif_metadata.get("bank_details") or {}
            bank_name = bank_details.get("bank_short_name") or bank_details.get(
                "bank_name"
            )
            bank_bin = bank_details.get("bank_bin")
            bank_account_no = bank_details.get("bank_account_number")
            bank_account_name = bank_details.get("bank_account_name")
            lines: list[str] = []
            if isinstance(share_amount, int):
                lines.append(f"Số tiền cần thanh toán: {share_amount:,} VND")
            if bank_name and bank_bin and bank_account_no:
                bank_line = (
                    f"Ngân hàng: {bank_name} ({bank_bin}) - STK {bank_account_no}"
                )
                if bank_account_name:
                    bank_line += f" - {bank_account_name}"
                lines.append(bank_line)
            if lines:
                share_block = "\n".join(lines) + "\n\n"

        plain_body = (
            f"Xin chào {member_name},\n\n"
            f"{message}\n\n"
            f"{share_block}"
            f"Thanh toán ngay: {debts_url}\n"
        )
        m.set_content(plain_body)

        share_block_html = ""
        if notif_metadata:
            share_amount = notif_metadata.get("share_amount")
            bank_details = notif_metadata.get("bank_details") or {}
            bank_name = html.escape(
                bank_details.get("bank_short_name")
                or bank_details.get("bank_name")
                or ""
            )
            bank_bin = html.escape(bank_details.get("bank_bin") or "")
            bank_account_no = html.escape(bank_details.get("bank_account_number") or "")
            bank_account_name = html.escape(bank_details.get("bank_account_name") or "")
            row_amount = (
                f"<p>💰 Số tiền: <b>{share_amount:,} VND</b></p>"
                if isinstance(share_amount, int)
                else ""
            )
            row_bank = ""
            if bank_name and bank_bin and bank_account_no:
                row_bank = (
                    f"<p>🏦 {bank_name} • {bank_bin} • {bank_account_no}"
                    + (f" • {bank_account_name}" if bank_account_name else "")
                    + "</p>"
                )
            if row_amount or row_bank:
                share_block_html = (
                    f'<div style="background:#f5f5f7;padding:12px;border-radius:8px;'
                    f'margin:16px 0">{row_amount}{row_bank}</div>'
                )

        html_body = (
            f"<p>Xin chào <b>{html.escape(member_name)}</b>,</p>"
            f"<p>{html.escape(message)}</p>"
            f"{share_block_html}"
            f'<p><a href="{debts_url}" '
            f'style="display:inline-block;background:#0a7cff;color:#fff;'
            f'padding:10px 16px;border-radius:6px;text-decoration:none">'
            f"Thanh toán ngay</a></p>"
        )
        m.add_alternative(html_body, subtype="html")
        return m

    def _send_sync(self, message: EmailMessage) -> None:
        """Blocking SMTP send. Always invoked via asyncio.to_thread."""
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:
            if settings.SMTP_USE_TLS:
                smtp.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            smtp.send_message(message)
