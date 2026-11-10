# Members

## Overview
The tenant member directory at `/t/{tenantId}/members`. It lists members
with their balances, supports server-side search and archived filtering, and
hosts the settlement flow, the member create/edit slide-overs, the archive
panel, and the inline member detail panel.

## Interface
- `MembersPage` — default export; reads `tenantId` from the params promise
  and owns the list, filter, and overlay state.
- `View` — the view mode type: `"list"` or `"balances"`.
- `view` / `searchQuery` / `debouncedQuery` / `filter` — the view and query
  state. `debouncedQuery` is the value actually sent to the API.
- `fetchDebtPairs(memberId)` — loads the debt pairs between the current
  member and a counterparty.
- `openSettleModal(memberId)` — opens the settlement dialog and starts the
  debt-pair fetch.
- `handleMemberClick(memberId)` — opens the inline detail panel.
- `handleDelete(memberId)` — confirms, then deletes the member.
- `MemberFilter` — the filter type consumed by `MemberListToolbar`.
- `emptyVariant` — the resolved empty state: `"no-members"`,
  `"all-archived"`, or `"no-matches"`.
- Subdirectories:
  - [Archive](./archive/EGM.md) — the deep-linkable archived-member view.
  - [Member Detail](./[memberId]/EGM.md) — the addressable member detail page.

## Invariants
- The search input is debounced by 300ms before it reaches the API. The
  debounced value is what is sent and what the effect depends on, so rapid
  typing does not fire one request per keystroke.
- The `archived` filter parameter is only sent when the filter is
  `"archived"`.
- The `members` filter keeps only rows that carry a `user_id`; for a tenant
  where every member is linked this is a no-op, kept for filter stability.
- The empty-state variant is resolved from three surfaces: a brand-new
  tenant with no filter is `"no-members"`, an archived filter with nothing
  left is `"all-archived"`, and a search or filter that zeroed the list is
  `"no-matches"`.
- A single debt pair is auto-selected so the QR modal opens immediately;
  multiple counterparties force the picker.
- The settlement dialog derives the creditor and debtor flags from the
  current member and the selected pair. Admins and owners get both, so they
  can confirm on behalf of anyone.
- The URL carries two kinds of state. `?edit={id}` opens the edit
  slide-over and `?new=1` opens the create slide-over; both are transient
  and are stripped from the URL once consumed. `?filter=` seeds the filter
  and is durable: the toolbar mirrors the active filter back into the URL so
  the selection is shareable and survives a refresh, and it is only dropped
  when the selection returns to "all".
- Deleting a member requires an explicit `confirm()`.

## Side Effects
- Calls `memberApi.list(tenantId, page, pageSize, { q, archived })` through
  `usePaginatedData`.
- Calls `settlementApi.debtPairs(tenantId, memberId)` when the settlement
  dialog opens.
- Calls `memberApi.delete(tenantId, memberId)` on delete.
- Child overlays (`CreateMemberForm`, `MemberEditForm`, `ArchiveSidePanel`,
  `MemberDetailSidePanel`, `SettlementQrModal`) own their own mutations and
  call back to refresh the list.
- Navigates with `router.replace` to consume the deep-link query params.
- Runs a GSAP entrance animation for the header and sections.

## Verification
- Run: `cd frontend && bun test`
