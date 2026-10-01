# Member Management

Admin guide for managing tenant members, ghost records, merges, archives, and the
activity log. Phase 01–10 of the ghost-portal matching & merge plan.

## Overview

The member module now supports:

- **Soft-delete + restore** — members are archived (not removed) when deleted.
  Default lists hide them; the side panel exposes them for restore.
- **Member merge** — two rows combine into one survivor. Transfers, events, and
  activity reassign to the survivor; the absorbed row archives. Merge is
  reversible for 24h via the audit entry.
- **Ghost badge** — every row shows whether it is a *ghost* (no linked user)
  or *linked* (a portal account is attached). Auto-linking runs after every
  portal join based on phone match.
- **Audit log** — every mutation touching members, ghost accounts, PINs, and
  share tokens records an immutable activity row at `/t/{tid}/activity`.

## Concepts

- **Member** — a tenant roster row with a display name and optional E.164 phone.
- **Ghost** — a member with no linked user account. They have a phone + PIN and
  identify via the share portal.
- **Linked user** — a portal account (`user_id`) tied to a member row via
  `linked_user`. Joining through the QR portal sets this.
- **Archived** — soft-deleted. Hidden from default lists, retained for audit and
  restore. The `archived_at` timestamp is set.
- **Merge** — combines two members into one. The absorbed row is archived; its
  transfers/events/activity are reassigned to the survivor. Merge is reversible
  for 24h via the audit entry.

## How to merge two members

1. Open **Members**. Select the two rows you want to merge (checkboxes on the
   left). The merge action button appears once two rows are picked.
2. Confirm in **MergeMemberDialog**. Review the preview:
   - Survivor: the row that keeps its ID and balance.
   - Absorbed: archived after merge; transfers + events reassigned.
3. Click **Merge**. A toast with **Undo** appears for 60s — only valid while no
   new activity has touched the survivor or absorbed row.

The audit log records `member.merged` with the survivor + absorbed IDs and the
reassigned counts. Use **Undo** from the toast, or call
`POST /api/tenants/{tid}/members/merge/{audit_id}/undo` within 24h.

## How to restore an archived member

1. Open **Members → View archived** (sidebar panel opens).
2. Pick a row, click **Restore**. The member returns to the active list and the
   `archived_at` clears.
3. The audit log records `archived` / `restored` per the event taxonomy.

## Ghost badges

| Badge | Meaning |
|---|---|
| **Ghost** | `user_id == null`. Has a phone + PIN, identifies via share portal. |
| **Linked** | A portal user is attached (`linked_user` set). |

Auto-linking runs after each portal join: a ghost whose phone matches an
existing member's phone is linked. The audit row `ghost.linked` records the
match.

## Reading the activity log

**Activity** (`/t/{tid}/activity`, admin only) shows every mutation touching
members, ghost accounts, and share tokens.

Filterable event names:

- `pin.changed` — ghost changed their own PIN.
- `pin.reset` — admin reset a member's PIN.
- `share_token.rotated` — admin rotated the tenant share token.
- `archived` / `restored` — archive / restore lifecycle.
- `member.merged` / `member.unmerged` — merge + undo.
- `ghost.linked` — portal auto-linked a ghost to a member.

Filter by event chip, by actor (member UUID), or by date range. Rows are
immutable: there is no PATCH/PUT/DELETE endpoint.

## Phone format

Member rows store phone numbers in **E.164** form: a leading `+`, country
code, then national number with no spaces or dashes. Examples:

- Vietnam: `+84912345678`
- US: `+14155552671`
- UK: `+442071838750`

The normalizer at `app/utils/phone.py` accepts common local forms
(`0912345678`, `84912345678`, `+84 91 234 56 78`) and rewrites them to E.164
on write. Stored values are always canonical, so downstream match logic
(ghost auto-link, phone search) sees a single normalized form.

When migrating legacy rows, run the one-shot normalization script — see
"Phone format errors" below.

## Troubleshooting

### "Phone format invalid"

Phones must be E.164 (`+84…`, `+1…`, etc). The normalizer strips spaces and
leading zeros, then prepends the country code if missing. Use
`POST /api/tenants/{tid}/members` with `phone: "+84909000101"`.

### "Cannot undo merge"

The undo window is 24h **and** no new activity may have touched the survivor
or absorbed row. If the user has a new transfer, settlement, or pin change
since the merge, undo is rejected.

### "Merge produces wrong survivor"

Pick the row whose **balance + debt history** you want to preserve as the
survivor. Transfers and events reassign to it; the absorbed row archives. The
undo toast appears for 60s.

### "Archived member not visible"

Default filters hide archived rows. Open the **View archived** side panel from
the toolbar, or pass `archived=true` to `GET /api/tenants/{tid}/members`.

### "Phone format errors on legacy data"

Pre-Migration entries may already be partially normalized. The safe recovery
is to run the normalization pass against existing rows:

```bash
cd backend && uv run python -m app.utils.phone --rewrite-all
```

This re-parses each `tenant_member.phone` value through the E.164
canonicalizer and writes back. Audit entries are written for every change so
the run is reversible.

### "Ghost link silent failure"

A portal join silently fails to auto-link a ghost row when the phone on the
user record (`user.register.phone`) does **not** match the ghost row's
canonical E.164. The user gets a fresh member row instead. Check:

1. Both phone values pass `app.utils/phone.normalize()` (same E.164).
2. The ghost row's `user_id` is still NULL (no manual link already).
3. The phone search query runs in the same transaction as the join.

If mismatch is confirmed, manually link via
`POST /api/tenants/{tid}/members/{member_id}/link-user/{user_id}`.
