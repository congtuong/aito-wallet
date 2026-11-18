"""Validation for the payment links a creditor publishes.

Only the creditor's own receive links are stored, and only on the hosts they
are minted on. Anything else could turn the payment dialog into a phishing
launcher, so a link that fails this check is rejected instead of stored.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

MOMO_HOSTS = frozenset({"momo.vn", "www.momo.vn", "nhantien.momo.vn"})
MOMO_LINK_MAX_LENGTH = 200
BANK_APP_ID_MAX_LENGTH = 20
_BANK_APP_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def normalize_bank_app_id(value: str | None) -> str | None:
    """Trim a VietQR app id (``mb``, ``vcb``); ``None`` for blank.

    The backend does not own the app catalogue (the client renders it from
    VietQR's published list), so this only enforces the shape an app id can
    take. An id the client does not know is ignored there.
    """
    if value is None:
        return None

    app_id = value.strip().lower()
    if not app_id:
        return None
    if len(app_id) > BANK_APP_ID_MAX_LENGTH or not _BANK_APP_ID.fullmatch(app_id):
        raise ValueError("Bank app id must be a short lowercase token (a-z, 0-9, -)")
    return app_id


def normalize_momo_link(value: str | None) -> str | None:
    """Trim *value*; ``None`` for blank. Raise ``ValueError`` when invalid."""
    if value is None:
        return None

    link = value.strip()
    if not link:
        return None
    if len(link) > MOMO_LINK_MAX_LENGTH:
        raise ValueError(f"MoMo link must be at most {MOMO_LINK_MAX_LENGTH} characters")

    parts = urlsplit(link)
    if (
        parts.scheme != "https"
        or parts.hostname not in MOMO_HOSTS
        or parts.username
        or parts.password
    ):
        raise ValueError(
            "MoMo link must be an https link on momo.vn or nhantien.momo.vn"
        )
    return link
