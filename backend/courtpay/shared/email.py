"""SMTP transport shared by every sender in the app.

``smtplib`` is blocking, so callers run this in a worker thread
(``asyncio.to_thread``). The connection settings, the optional TLS
handshake and the optional login all live here so the transactional
senders (``services/auth/email_sender.py``) and the notification
dispatcher (``services/notifications/dispatchers.py``) speak to SMTP
exactly the same way.
"""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from courtpay.config import settings


def send_email_blocking(message: EmailMessage) -> None:
    """Deliver *message* over SMTP. Blocking — call it off the event loop."""
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.starttls()
        if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
            smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        smtp.send_message(message)
