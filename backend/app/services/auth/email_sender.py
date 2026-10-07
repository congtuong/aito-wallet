"""Email-sender abstraction.

Centralizes SMTP config + transport so individual senders stay small. New
sender flows (verification code, marketing, etc.) subclass ``EmailSender``
and override only the abstract ``build_message`` method.

The SMTP layer is wrapped in ``asyncio.to_thread`` because ``smtplib`` is
blocking. When SMTP isn't configured — the default in dev / test —
``send`` is a no-op so the rest of the request can complete (verifying
the code, for instance, must still work without a live SMTP server).
"""

from __future__ import annotations

import asyncio
import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage

from app.config import settings


class EmailSender(ABC):
    """Abstract base for all transactional email senders."""

    async def is_configured(self) -> bool:
        return bool(settings.EMAIL_ENABLED and settings.SMTP_HOST)

    async def send(self, message: EmailMessage) -> None:
        if not await self.is_configured():
            return
        await asyncio.to_thread(self._send_blocking, message)

    def _send_blocking(self, message: EmailMessage) -> None:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:
            if settings.SMTP_USE_TLS:
                smtp.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            smtp.send_message(message)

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
        msg = EmailMessage()
        msg["Subject"] = "Reset your password"
        msg["To"] = to_email
        msg.set_content(
            f"Hello {name},\n\nUse this link to reset your password:\n{reset_url}\n"
        )
        return msg


class VerificationCodeEmailSender(EmailSender):
    async def build_message(
        self,
        *,
        to_email: str,
        name: str,
        code: str,
        ttl_minutes: int = 15,
    ) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = "Your CourtPay verification code"
        msg["To"] = to_email
        msg.set_content(
            f"Hello {name},\n\n"
            f"Your verification code is: {code}\n"
            f"This code expires in {ttl_minutes} minutes.\n\n"
            f"If you did not request this, ignore this email.\n"
        )
        return msg
