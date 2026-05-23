import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.config import settings


class PasswordResetEmailSender(Protocol):
    async def send_password_reset_email(
        self,
        *,
        email: str,
        name: str,
        reset_url: str,
    ) -> None: ...


class SmtpPasswordResetEmailSender:
    async def send_password_reset_email(
        self,
        *,
        email: str,
        name: str,
        reset_url: str,
    ) -> None:
        if not settings.EMAIL_ENABLED or not settings.SMTP_HOST:
            return

        message = EmailMessage()
        message["Subject"] = "Reset your password"
        message["From"] = settings.EMAIL_FROM
        message["To"] = email
        message.set_content(
            f"Hello {name},\n\nUse this link to reset your password:\n{reset_url}\n"
        )

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:
            if settings.SMTP_USE_TLS:
                smtp.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            smtp.send_message(message)
