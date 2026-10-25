---
title: "One link per group — the member's own phone number is the identifier"
description: "Replace the per-member sign-in link with a single tenant-wide link. The member identifies themselves with the phone number they already gave the group, and the PIN portal becomes the first-login bootstrap that turns them into a real account."
type: feature
priority: P1
effort: 2d
status: in_progress
created: 2026-10-25
branch: main
tags: [ghost, portal, auth, security, frontend, backend]
---

# One link per group

## Outcome

A group shares **one** link. Every member of that group opens it, types
**their own phone number** and their PIN, and is in. There is no per-member
link to lose, forward, or fail to deliver.

The member is not asked to remember anything new: the phone number is the one
they gave the group, and the admin's member list already shows it.

On that first sign-in the portal takes them straight into creating a real
account, with the phone prefilled. Completing it links the ghost row to the
new account, and the member stops being a ghost — the PIN is retired.

## Evidence (measured, not assumed)

| Signal | Value |
|---|---|
| The portal already resolves a member without a per-member link | the tenant share landing's "sign in with PIN" routes to `/share/pin?share_token=…` with **no** `member_id` (`share/page.tsx:109`) |
| The phone is **already the ghost→user bridge** | `_merge_ghost_for_phone` links the ghost row, **clears `pin_hash`**, bumps `auth_version`, logs `ghost_merged` (`tenants/service.py:203`) — and it is already wired into the join flow (`:148`) |
| The register flow already accepts the share context | `RegisterRequest` takes `share_token` + `tenant_id` (`schemas/auth.py`) |
| The register flow already collects a phone | `RegisterRequest.phone` |
| The admin's member list **already shows the phone** | `MembersListView.tsx:141` — `member.phone || "-"` |
| The phone is unique per active member of a tenant | `_assert_phone_available` (`members/service.py:175`) — service-level, compares both the E.164 and the raw form |
| The phone is **optional today** | `MemberCreate.phone: PhoneStr = None`; the form sends `undefined` when blank (`MemberForm.tsx:56`) |
| Phone-less members in the dev database | **23 of 28** |
| The guess budget today | keyed `(member_id, ip)` — 5 wrong / 15 min **per member**; a `member_id` that does not resolve moves **no counter** |
| The tenant's `share_token` | also the iCal feed's secret, and it already travels in every per-member link and every calendar subscription |

### The consequence that decides the design

The per-member link was silently doing the work of a rate limit that does
not exist: you could only try members whose links you held. With one shared
link, and an identifier the caller chooses, a caller could sweep a group —
five PINs per member, unbounded by the group's size, and a member id that
does not resolve costs nothing.

So the shared link requires a **group-wide** budget:
**20 wrong PINs / 15 min per `(tenant_id, ip)`** — checked before the
per-member window, because it is the outer bound. It is deliberately **not**
reset by a successful sign-in: otherwise someone holding one member's PIN
could clear the group's budget at will and keep guessing the rest.

## Design

**The identifier is the phone.** The member types it; the admin reads it
off the member list (already shown). The server normalises it the same way
the member create path does, and compares both the E.164 and the raw form —
exactly as `_assert_phone_available` does — so a member who types
`0912345678` finds the row stored as `+84912345678`.

**The phone becomes required for new members.** `MemberCreate.phone` stops
being optional. That is the one rule change, and it is what lets the phone
be the sole identifier. The column stays nullable in the database: the 23
existing phone-less rows are a legacy fact, they never had portal access
by phone, and the member edit form lets the admin set one. The member list
flags them, so the admin can fix them rather than wonder why a member
cannot sign in.

**No second identifier.** The short generated member code is removed —
the column, the migration, the generation, the schema field and the UI. One
concept, not two.

**The portal is a first-login bootstrap.** A ghost who signs in with their
phone and PIN is taken into account creation, phone prefilled. Completing
it registers the account, the join merges the ghost by phone, and the PIN
is cleared — the member is a real user from then on. If they abandon it,
their PIN still works and they carry on as a guest: the PIN row is only
cleared by the merge, so nobody is stranded.

**The legacy per-member link keeps working.** Those links are already in
group chats. `member_id` is still accepted; the form simply does not ask
for a phone when the URL already names the member.

## Constraints

- The PIN is a bootstrap credential. It is cleared by the merge (already
  happens) and never a way to become a real user by itself.
- The per-member lockout stays per member: one person's lockout must not
  lock the group.
- A wrong phone and a wrong PIN must return the same error, so neither
  space can be enumerated by response.
- Existing per-member links keep signing in.
- The portal is public and bilingual (en/vi), phone-first.
- The tenant's `share_token` stays the portal's tenant door. It is already
  the iCal secret and already travels in every member link, so the shared
  link does not widen its exposure — but the two doors are one key, and
  separating them is a deliberate future decision, not an oversight.

## Non-goals

- Changing the merge mechanic — it exists and works.
- Real-user (password) authentication.
- The marketing landing page.
- Self-service PIN recovery.

## Acceptance criteria

1. The admin copies **one** link per tenant; the per-member copy-link
   button is gone, and every member row shows the phone the admin reads
   out.
2. A member opens the link, types their phone and PIN, and lands in
   account creation with the phone prefilled.
3. Completing that registration links the ghost: `user_id` is set,
   `pin_hash` is cleared, and a later PIN sign-in answers `pin_required`.
4. A member with no phone cannot be created — the form requires it and
   the API rejects it.
5. A member row with no phone (a legacy one) is flagged for the admin.
6. A wrong phone and a wrong PIN return the same error.
7. The group's budget stops a sweep spread across several members.
8. A legacy per-member link still signs in.
9. Every existing member keeps working; no link in a chat breaks.

## Phases

- **Phase 01 — backend.** Drop the member code; require the phone;
  resolve the member by phone inside the token's tenant; the group's guess
  budget; the phone uniqueness guarantee; the login response carries what
  the onboarding needs. — done (`a4796c5`)
- **Phase 02 — frontend.** The PIN page asks for the phone; the legacy
  path; the post-sign-in onboarding route with the phone prefilled; the
  member list shows and flags the phone. — done (`e0da55b`)
- **Phase 03 — verification.** The e2e journeys, the unit tests, and the
  proof that the budget holds. — done: 580 backend tests, 402 frontend
  tests, 18 e2e journeys, and the whole flow driven through a real
  browser.

## One thing the plan did not say

The merge by phone cannot see a member row with **no phone on file** —
and the legacy per-member links are exactly those rows. Such a member
would have ended up with a second row beside their old one, their balance
left behind.

The fix is the token the PIN sign-in already mints: it names the member
who signed in, so the registration presents it and the join takes over
that exact row. The token is the proof — it is minted only after the PIN
was verified, and a row is only taken over when it is in the tenant being
joined. The row picks up the account's phone on the way, so it is
identifiable at the shared link from then on. — done (`75022b9`)

## Rollout

The phone becoming required affects only **new** members. Existing rows are
untouched: they keep their PIN and their per-member links, and the admin
can give them a phone from the member edit form. Nothing that works today
stops working.
