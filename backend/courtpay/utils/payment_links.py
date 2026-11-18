"""Validation for the payment links a creditor publishes.

Only the creditor's own receive links are stored, and only on the hosts they
are minted on. Anything else could turn the payment dialog into a phishing
launcher, so a link that fails this check is rejected instead of stored.
"""

from __future__ import annotations

from urllib.parse import urlsplit

MOMO_HOSTS = frozenset({"momo.vn", "www.momo.vn", "nhantien.momo.vn"})
MOMO_LINK_MAX_LENGTH = 200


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
