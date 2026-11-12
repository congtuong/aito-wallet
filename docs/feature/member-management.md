# Member Management

Admin guide for the active member list. Covers archive, restore, role
changes, search, and the ghost / PIN-auth pathway.

## Overview

A tenant member is a `tenant_members` row. Each row carries:

- `user_id` — nullable. `NULL` means the member is a **ghost**
  (PIN-only); a non-null UUID means the row is **linked** to a real
  `User` account. Linked rows may still hold a `pin_hash` for
  alternate auth via `/t/<id>/share/pin`.
- `pin_hash` — bcrypt cost 12, present for ghost rows and optionally
  for linked rows that opt into PIN auth.
- `pin_disabled_at` — set when the row is locked out (10 wrong PINs /
  24h); admin runs **Reset PIN** to clear it.
- `auth_version` — incremented on PIN change, clear, or phone-match
  merge; outstanding JWTs carrying the old value are invalidated on
  the next member-scoped request.

Members are managed through one list, with two states:

- **Active** — default list.
- **Archived** — soft-deleted. Hidden from the default list; visible
  in the **View archived** side panel.

Mutations that touch a member record — create, archive, restore, merge,
role change, PIN reset — append a row to the activity log
(`/t/{tid}/activity`).

Ownership can only be granted or revoked by an `owner`. That applies to
every path that can hand it out: creating an `owner` (or `tenant_admin`)
member, changing a role, merging two rows (the stronger role carries
onto the survivor), restoring an archived row with that role, and
removing one. An admin can still manage `member`/`admin` rows normally,
and the tenant always keeps at least one active `owner`.

## Concepts

- **Member** — a tenant roster row. Linked to a real `User` when
  `user_id` is set; PIN-only (ghost) when `user_id` is NULL.
- **Ghost** — `user_id IS NULL`. Auth is a 6-digit PIN served by
  `POST /api/auth/ghost-login`. The member row carries
  `pin_hash` + `auth_version` so brute force is bounded and a reset
  invalidates outstanding tokens.
- **Linked** — `user_id IS NOT NULL`. Primary auth is email/password
  (or Google OAuth); the row can still hold a `pin_hash` for an
  alternate PIN login through the same ghost-portal endpoint.
- **Archived** — soft-deleted. Hidden from default lists, retained for
  audit and restore. The `archived_at` timestamp is set.
- **Role** — `owner | admin | member | guest`. Owners and admins can
  manage members; members and guests have read-only access to most
  product surfaces. The `guest` role is the role of a ghost row; a
  linked row may also carry the `guest` role when an admin wants the
  same permissions surface.
- **Phone-match merge** — when a real user registers via the share
  portal and the supplied phone matches a ghost row in the same
  tenant, the ghost row is merged: `user_id` is set, `pin_hash`
  cleared, `auth_version` bumped. The merge happens inside the same
  atomic transaction as the user creation; no orphan ghost row is
  left behind.

## Visual indicators

- **Guest badge** — amber chip in the members list next to the
  member's name when `user_id IS NULL`. Signals to admins that the
  row is PIN-only.
- **PIN indicator** — small key icon next to the member's name when
  the API reports `has_pin: true` and `user_id IS NOT NULL`. Signals
  that the linked member has an alternate PIN login. The response
  carries only that flag; the bcrypt hash stays server-side (a
  six-digit PIN's hash is crackable offline).

## How to archive a member

1. Open **Members** (`/t/{tid}/members`).
2. Find the row. Click the row's action menu → **Archive**.
3. Confirm in the dialog. The member disappears from the default list.
4. The audit log records `archived` with the member UUID and the
   actor.

The member's balance, transfers, events, and activity history are
retained; only the active-list filter hides them.

## How to restore an archived member

1. Open **Members → View archived** (toolbar).
2. Pick the row, click **Restore**. The member returns to the active
  list and `archived_at` clears.
3. The audit log records `restored` with the same audit metadata.

## How to change a member's role

1. Open the member's detail view.
2. Pick the new role from the role selector. Save.
3. The audit log records the role change with `from` and `to` values.

Only an `owner` may grant or revoke the `owner` (or `tenant_admin`)
role. Admins can move people between `member` and `admin`. A tenant
always keeps at least one active owner, so the last owner cannot
demote or archive themselves.

## How to reset a member's PIN

PIN reset is the **only** admin-side credential action, and it applies to
ghost rows only.

1. Open **Members** (`/t/{tid}/members`).
2. Find the ghost row and click the **Reset PIN** button in the row's
   action area. A member who has a real account is refused here (the API
   answers `409`): they set their own PIN from the member portal, so an
   admin never holds a credential for someone's account.
3. Confirm in the dialog. The backend generates a fresh 6-digit PIN,
   bumps `auth_version` (invalidating outstanding ghost JWTs),
   clears `pin_disabled_at`, and writes a `pin_reset` audit row.
4. The success modal shows the plaintext PIN once with a copy button.
   Share it with the member out-of-band; the platform will not display
   it again.

The audit log records `pin_reset` with the member UUID and the actor.

## Phone format

## Search and filters

- **Name search** — fuzzy match on the `name` column.
- **Role filter** — `owner | admin | member | guest`.
- **Archived filter** — `active` (default) or `archived` (via the
  side panel).

## Phone format

Phone numbers are stored in **E.164** form: a leading `+`, country
code, then the national number with no spaces or dashes. Examples:

- Vietnam: `+84912345678`
- US: `+14155552671`
- UK: `+442071838750`

The normalizer at `app/utils/phone.py` accepts common local forms
(`0912345678`, `84912345678`, `+84 91 234 56 78`) and rewrites them
to E.164 on write. Stored values are always canonical.

## Troubleshooting

### "Archived member not visible"

Default filters hide archived rows. Open **View archived** from the
toolbar, or call `GET /api/tenants/{tid}/members?archived=true`.

### "Phone format invalid"

Phones must be E.164. The normalizer strips spaces and leading
zeros, then prepends the country code if missing. Use
`POST /api/tenants/{tid}/members` with `phone: "+84909000101"`.

### "Cannot change role to owner"

Granting or revoking `owner` (and `tenant_admin`) is owner-only — an
admin cannot promote themselves, a colleague, or a ghost they control.
Sign in as an owner to make the change; several owners may coexist.

### "Last owner cannot demote themselves"

A tenant must always have at least one `owner`. If you are the only
owner, promote another member to `owner` first, then demote yourself.

## Related files

- `backend/courtpay/routers/members.py` — list, search, create, update.
- `backend/courtpay/routers/member_archive.py` — archive and restore
  endpoints.
- `backend/courtpay/services/members/service.py` — service layer.
- `backend/courtpay/utils/phone.py` — E.164 normalizer.
- `frontend/app/(app)/t/[tenantId]/members/` — list + detail views.
- `frontend/app/(app)/t/[tenantId]/members/archive/` — archived panel.

## UX notes (frontend only)

- The list uses one desktop table and one mobile-card row, sharing the
  `MemberActionMenu` so the action cluster (Reset PIN, Settle, Edit,
  Delete) lives in a single place. Row click opens the detail side
  panel; action buttons stop propagation so clicks don't trigger both.
- The detail side panel renders the same `MemberDetailTabs` content as
  the dedicated detail page. Admins get Edit / Reset PIN / Delete
  shortcuts in the panel footer so they don't need to close it to act.
- Empty states are differentiated:
  - **No members yet** — surfaces an `Add first member` CTA.
  - **No matches** — when a search/filter zeros the list, surfaces a
    `Clear search` CTA in addition to `Add member`.
  - **All archived** — surfaces `View archived` so the admin can
    restore the rows in one click.
- Loading uses row-level skeletons (`MemberRowSkeleton`) instead of a
  centered spinner so the table chrome stays stable across reloads.
