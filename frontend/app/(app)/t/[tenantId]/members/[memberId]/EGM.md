# Member Detail

## Overview
The standalone member detail page at `/t/{tenantId}/members/{memberId}`. It
fetches the member, pre-warms the tab data, and hands everything to the
shared `MemberDetailHeader` and `MemberDetailTabs` components. The member
directory opens the same content inline in a side panel; this route is the
addressable version.

## Interface
- `MemberDetailPage` — default export; reads `tenantId` and `memberId` from
  the params promise and owns the load effect.
- `Props` — the page props: `params: Promise<{ tenantId: string; memberId: string }>`.
- `member` / `activity` / `transfers` / `events` / `debtPairs` — the loaded
  state handed to the tabs.
- `loading` / `error` — the load status flags.

## Invariants
- The member itself is loaded first and alone. The tab data is fetched in
  parallel afterwards with `Promise.allSettled`, so one failing tab source
  never blanks the whole page.
- Activity is filtered to the entries whose `member_id` matches this member.
- Transfers are filtered to the ones where this member is either the
  `from_member_id` or the `to_member_id`.
- The load effect is cancellation-safe: a `cancelled` flag is set on
  unmount and every write is guarded by it.
- A load failure surfaces the message and offers a back link to
  `/t/{tenantId}/members` instead of a blank screen.

## Side Effects
- Calls `memberApi.getById(tenantId, memberId)`.
- Calls `activityApi.list`, `transferApi.list`, `eventApi.list`, and
  `settlementApi.debtPairs` for the tenant/member pair.
- Shows an error toast when the load fails.
- Navigates back to the member list on the error path.

## Verification
- Run: `cd frontend && bun test`
