"""One outbound action link: a row that records the decision, and a token.

The token is deterministic — an HMAC over this row's fields — so it is never
stored: the row keeps only the lifecycle (``expires_at`` / ``used_at`` /
``revoked_at``) and the dispatcher can rebuild the same URL on every retry.
Anything stored in ``notif_metadata`` is readable through the notifications
API, so no secret material may live there.
"""

import base64
import hashlib
import hmac
import uuid
from datetime import datetime, timedelta

from courtpay.config import settings
from courtpay.models.notification_action_token import NotificationActionToken
from courtpay.shared.time import now_naive_utc

#: How long a link in an email or Telegram message keeps working. After this
#: the member has to open the web app, where the notification is still there.
TOKEN_TTL = timedelta(days=30)


def configured() -> bool:
    """Whether action links are enabled at all."""
    return bool(settings.ACTION_TOKEN_SECRET)


def _key() -> bytes:
    secret = settings.ACTION_TOKEN_SECRET
    if not secret:
        raise RuntimeError("ACTION_TOKEN_SECRET is not configured")
    return secret.encode()


def _mac(key: bytes, payload: str) -> bytes:
    return hmac.new(key, payload.encode(), hashlib.sha256).digest()


def _canonical(row: NotificationActionToken) -> str:
    return "|".join(
        (
            str(row.notification_id),
            str(row.member_id),
            row.action,
            row.target_type,
            str(row.target_id),
            row.terms_digest,
            row.expires_at.isoformat(),
        )
    )


def encode(row: NotificationActionToken) -> str:
    """The opaque token for this row, derivable only by this service."""
    key = _key()
    body = base64.urlsafe_b64encode(row.id.bytes).rstrip(b"=").decode()
    signature = base64.urlsafe_b64encode(_mac(key, _canonical(row))).rstrip(b"=")
    return f"{body}.{signature.decode()}"


def _row_id(token: str) -> uuid.UUID | None:
    body = token.split(".", 1)[0]
    try:
        raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        return uuid.UUID(bytes=raw)
    except (ValueError, TypeError):
        return None


def signature_matches(token: str, row: NotificationActionToken) -> bool:
    """Whether ``token`` was minted for this row (constant time)."""
    parts = token.split(".")
    if len(parts) != 2:
        return False
    expected = base64.urlsafe_b64encode(_mac(_key(), _canonical(row))).rstrip(b"=")
    return hmac.compare_digest(parts[1].encode(), expected)


def token_row_id(token: str) -> uuid.UUID | None:
    return _row_id(token)


def expires_at(now: datetime | None = None) -> datetime:
    return (now or now_naive_utc()) + TOKEN_TTL
