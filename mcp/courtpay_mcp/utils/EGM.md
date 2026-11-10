# Utils

## Overview

Small shared helpers used by the tool and repository layers. The package is
intentionally minimal — helpers land here only when more than one caller needs
the same behaviour.

## Interface

- `parse_iso_datetime(value)` — parse an ISO-8601 string into a `datetime`; accepts a trailing `Z` as UTC, returns `None` for `None` or empty input, and raises `ValueError` for unparseable strings.

## Invariants

- `parse_iso_datetime` never guesses a timezone: a string without an offset produces a naive `datetime`, and only an explicit `Z`/offset is treated as UTC.
- `None` and the empty string both map to `None` rather than raising, so optional timestamp fields can be passed straight through.
- A malformed value raises `ValueError` — it is never silently swallowed or coerced to `None`.
- The `Z` suffix is replaced with `+00:00` only as a fallback after the plain `datetime.fromisoformat` attempt fails.

## Side Effects

- None. These are pure functions with no I/O, no database access, and no global state.

## Verification

- Run: `cd mcp && uv run pytest`
