# courtpay/services/members

> Domain rules: `docs/domain/members-auth.md`. This file owns this package's
> symbols and local traps only.

## Overview

Tenant membership: creating members (with or without an account), searching
and resolving them, editing them, archiving and restoring them, the
per-member sign-in PIN, and the balance arithmetic that the finance flows
depend on.

## Interface

### `members.py` — router prefix `/api/tenants/{tenant_id}/members`, tag `members`

- `GET /api/tenants/{tenant_id}/members` → `PaginatedResponse[MemberResponse]` — list members with their balances. Supports fuzzy search on name/phone, plus role and archived filters. Archived members are excluded by default.
- `GET /api/tenants/{tenant_id}/members/resolve` → `MemberResolveResponse` — resolve one member from an exact name (or an explicit id). Archived members are excluded.
- `POST /api/tenants/{tenant_id}/members` → `MemberCreateResponse` (201) — create a member. Admin only. Without `user_id` the member is a *ghost* with a 6-digit PIN, returned once in plaintext.
- `GET /api/tenants/{tenant_id}/members/{member_id}` → `MemberResponse` — self or admin only.
- `PATCH /api/tenants/{tenant_id}/members/{member_id}` → `MemberResponse`.
- `DELETE /api/tenants/{tenant_id}/members/{member_id}` — 204 — soft-delete / archive.
- `POST /api/tenants/{tenant_id}/members/me/pin/code` — 202 — email the code that confirms a PIN change.
- `POST /api/tenants/{tenant_id}/members/me/pin` — set, initialize or change **your own** sign-in PIN.
- `POST /api/tenants/{tenant_id}/members/{member_id}/set-pin` — admin-only; the admin picks the six digits.
- `POST /api/tenants/{tenant_id}/members/{member_id}/reset-pin` → `ResetPinResponse` — admin-only; generates a random PIN returned once in plaintext.
- `_pin_matches(pin_hash, candidate) -> bool` — true when the candidate matches the member's stored PIN hash.

### `member_archive.py` — router prefix `/api/tenants/{tenant_id}/members`, tag `members`

- `GET /api/tenants/{tenant_id}/members/archived` → `PaginatedResponse[MemberResponse]` — admin only.
- `POST /api/tenants/{tenant_id}/members/{member_id}/restore` → `MemberResponse` — admin only.

### `service.py`

- `MemberService`
  - `create(...)`, `resolve(...)`, `list(...)`, `list_archived(...)`, `update(...)`, `remove(...)`, `restore(...)`
- `AmbiguousMemberError(ValueError)` — raised when an exact-name lookup matches more than one member. Carries the candidate ids so the caller can ask which member was meant.
- `_parse_member_uuid` — parse an identifier as a UUID, or return `None` when it is not one.
- `_raise_if_ambiguous` — raise `AmbiguousMemberError` on an ambiguous exact-name lookup.
- `_archived_filter` — the `archived_at` filter clause for a given scope.
- `_phone_search_patterns` — the phone `ilike` patterns used by the fuzzy member search.
- `_extra_digit_phone_patterns` — extra phone patterns for an all-digit search term.

### `balance.py`

- `recalculate(db, member_id, ...)` — recompute a member's balance from scratch.
- `remaining_debt(db, member_id, ...)` — total remaining amount the member still owes across pending/partial debts.
- `credit(db, member_id, ...)` — net credit available to the member (a positive balance).

## Invariants

- **A member without a `user_id` is a ghost.** The plaintext PIN is returned
  exactly once, at creation or reset; only the bcrypt hash is persisted.
- **The PIN is the group's shared-link credential**, so changing it needs
  more than the current PIN: a code sent to the member's account email
  confirms the change (`/me/pin/code`).
- **`current_pin` is required to change an existing PIN.** Setting the
  first PIN needs no current one.
- **A PIN reset bumps `auth_version`**, which invalidates the member's
  outstanding sessions.
- **A non-admin member can only read their own row.** `GET /members/{id}`
  is self-or-admin.
- **Archived members are hidden by default.** They are excluded from the
  list and from the resolve lookup; the admin-only archived list is the
  only way to see them.
- **Removing a member is a soft delete.** The row stays with `archived_at`
  set, so the finance history keeps its foreign keys.
- **Balance formula.** `recalculate` sums: completed topup transfers to the
  member (`from_member_id IS NULL`) plus the `remaining_amount` of
  pending/progressing/partially-paid debts owed *to* the member, minus the
  amounts the member owes.
- **A malformed PIN hash is a mismatch, not an exception.** `_pin_matches`
  returns False rather than raising — a wrong PIN must never read as a
  server error.
- **Phone search tolerates local formats.** Stored phones are canonical
  E.164, so a raw `0912` query would miss `+84912345678`; the search
  patterns cover both spellings.

## Side Effects

- Database reads and writes on `tenant_members` (including `pin_hash`,
  `pin_disabled_at`, `auth_version`, `archived_at`, `balance`).
- Enqueues the PIN-change confirmation email on ARQ.
- The PIN-change path writes an `activity_logs` row; the write happens in
  the auth package (`services/auth/pin_reset.py`), through
  `courtpay.shared.activity.log_activity`, with the actions `pin_set`
  and `pin_reset`.
- `recalculate` rewrites the member's `balance` column.

## Verification

- Run: `cd backend && uv run pytest`
