"""Email-sender abstraction.

Centralizes SMTP config + transport so individual senders stay small. New
sender flows (verification code, marketing, etc.) subclass ``EmailSender``
and override only the abstract ``build_message`` method.

The SMTP layer is wrapped in ``asyncio.to_thread`` because ``smtplib`` is
blocking. When SMTP isn't configured — the default in dev / test —
``send`` is a no-op so the rest of the request can complete (verifying
the code, for instance, must still work without a live SMTP server).

Every message ships both parts: the plain-text body stays the source of
truth for screen readers, watches and text-only clients, and the HTML part
is wrapped in the shared CourtPay chrome (``courtpay.shared.email_templates``).
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from email.message import EmailMessage

from courtpay.config import settings
from courtpay.shared import email_templates as tpl
from courtpay.shared.email import send_email_blocking


class EmailSender(ABC):
    """Abstract base for all transactional email senders."""

    async def is_configured(self) -> bool:
        return bool(settings.EMAIL_ENABLED and settings.SMTP_HOST)

    async def send(self, message: EmailMessage) -> None:
        if not await self.is_configured():
            return
        await asyncio.to_thread(self._send_blocking, message)

    # The SMTP transport itself lives in ``courtpay.shared.email`` so the
    # notification dispatcher sends through the very same code path.
    _send_blocking = staticmethod(send_email_blocking)

    @abstractmethod
    async def build_message(self, *, to_email: str, **ctx) -> EmailMessage: ...

    async def send_to(self, *, to_email: str, **ctx) -> None:
        msg = await self.build_message(to_email=to_email, **ctx)
        msg["From"] = settings.EMAIL_FROM
        await self.send(msg)


class PasswordResetEmailSender(EmailSender):
    async def build_message(
        self, *, to_email: str, name: str, reset_url: str
    ) -> EmailMessage:
        subject = "Reset your password"
        plain = f"Hello {name},\n\nUse this link to reset your password:\n{reset_url}\n"
        body = (
            tpl.paragraph(f"Hello {tpl.escape(name)},")
            + tpl.paragraph(
                "Someone asked to reset the password for this CourtPay account. "
                "Use the button below to choose a new one."
            )
            + tpl.cta(reset_url, "Reset password")
            + tpl.muted(
                "The link works once and expires shortly. If the button does not "
                "open, copy this address into your browser:"
            )
            + tpl.fallback_link(reset_url)
        )
        html_body = tpl.layout(
            preheader="Choose a new password for your CourtPay account.",
            tag="Security",
            title=subject,
            body_html=body,
            footer_note=(
                "You are receiving this because a password reset was requested "
                "for this address. If it was not you, you can ignore this email — "
                "your password stays unchanged."
            ),
        )
        return _message(to_email=to_email, subject=subject, plain=plain, html=html_body)


class VerificationCodeEmailSender(EmailSender):
    async def build_message(
        self,
        *,
        to_email: str,
        name: str,
        code: str,
        ttl_minutes: int = 15,
    ) -> EmailMessage:
        subject = "Your CourtPay verification code"
        plain = (
            f"Hello {name},\n\n"
            f"Your verification code is: {code}\n"
            f"This code expires in {ttl_minutes} minutes.\n\n"
            f"If you did not request this, ignore this email.\n"
        )
        body = (
            tpl.paragraph(f"Hello {tpl.escape(name)},")
            + tpl.paragraph("Use this code to confirm your email address.")
            + tpl.code_block(code, note=f"Expires in {ttl_minutes} minutes.")
            + tpl.muted(
                "If you did not request this, ignore this email — no account is "
                "confirmed without the code."
            )
        )
        html_body = tpl.layout(
            preheader=f"Your CourtPay verification code expires in {ttl_minutes} minutes.",
            tag="Security",
            title=subject,
            body_html=body,
            footer_note=(
                "You are receiving this because this address was used to sign up "
                "for CourtPay."
            ),
        )
        return _message(to_email=to_email, subject=subject, plain=plain, html=html_body)


def _message(*, to_email: str, subject: str, plain: str, html: str) -> EmailMessage:
    """Build a multipart message: plain text first, HTML as the alternative."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["To"] = to_email
    msg.set_content(plain)
    msg.add_alternative(html, subtype="html")
    tpl.add_logo(msg)
    return msg
