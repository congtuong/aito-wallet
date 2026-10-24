"""Phone number normalization to E.164.

Single source of truth for canonical phone storage. All writers route through
``to_e164`` and all reads compare via ``is_valid_e164`` / ``normalize_or_none``.

Default region is ``VN`` (override via ``PHONE_DEFAULT_REGION`` env var).
"""

import os

import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberFormat

DEFAULT_REGION = os.environ.get("PHONE_DEFAULT_REGION", "VN")


def to_e164(raw: str | None) -> str | None:
    """Normalize a free-form phone string to canonical E.164 (``+84xxxxxxxxx``).

    Returns ``None`` when the input cannot be parsed. Whitespace, parentheses,
    and dashes are tolerated; missing leading ``+`` is inferred via the
    configured default region.
    """
    if raw is None:
        return None
    if not raw.strip():
        return None

    try:
        parsed = phonenumbers.parse(raw, DEFAULT_REGION)
    except NumberParseException:
        return None

    if not phonenumbers.is_valid_number(parsed):
        return None

    return phonenumbers.format_number(parsed, PhoneNumberFormat.E164)


def is_valid_e164(value: str | None) -> bool:
    """True when *value* is already in canonical E.164 form."""
    if not value:
        return False
    try:
        return phonenumbers.is_valid_number(phonenumbers.parse(value, None))
    except NumberParseException:
        return False


def normalize_or_none(value: str | None) -> str | None:
    """Normalize to E.164; return ``None`` when input is empty.

    For unparseable input, returns the original raw string for manual review
    (per spec risk: legacy phones that fail libphonenumber parse).
    """
    if value is None or not value.strip():
        return None
    normalized = to_e164(value)
    if normalized is not None:
        return normalized
    return value
