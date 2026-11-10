# courtpay/utils

## Overview

The single source of truth for phone-number normalization. Every writer of a
phone number routes through `to_e164`, and every comparison of a stored phone
uses `is_valid_e164` / `normalize_or_none`. Centralizing the rule here keeps
the database free of half-baked raw phone values and keeps the "canonical
E.164" definition written once instead of per call site.

## Interface

- `to_e164(value: str | None) -> str | None` — Normalize a free-form phone
  string to canonical E.164 (`+84xxxxxxxxx`). Returns `None` when the input
  cannot be parsed. Whitespace, parentheses and dashes are tolerated; a
  missing leading `+` is accepted.
- `is_valid_e164(value: str | None) -> bool` — True when the value parses as an international number (a leading `+` is required) and libphonenumber considers it valid. It checks validity, not the canonical E.164 rendering: `"+44 7911 123456"` is accepted, `"0912345678"` and `"0044 7911 123456"` are not.
- `normalize_or_none(value: str | None) -> str | None` — Normalize to E.164;
  returns `None` for empty input. For unparseable input it returns the
  original raw string for manual review (legacy phones that fail the
  libphonenumber parse are preserved rather than dropped).
- `DEFAULT_REGION: str` — Default parsing region, read from the
  `PHONE_DEFAULT_REGION` environment variable, defaulting to `"VN"`.

## Invariants

- `to_e164` returns either a canonical E.164 string (`+` followed by digits,
  no separators) or `None` — never a partially normalized value.
- `normalize_or_none` differs from `to_e164` in exactly one way: it preserves
  an unparseable non-empty input verbatim instead of collapsing it to `None`.
- The default region is `VN` unless `PHONE_DEFAULT_REGION` overrides it; the
  override is read once at import time.
- Callers that persist a phone must not re-implement parsing — the model
  mixin `PhoneNormalizedMixin` in `../models/EGM.md` delegates here.

## Side Effects

- Reads the `PHONE_DEFAULT_REGION` environment variable at import time.
- Uses the `phonenumbers` parsing library; no network, disk or database
  access.

## Verification

- Run: `cd backend && uv run pytest`
