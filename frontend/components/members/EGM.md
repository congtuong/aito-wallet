# Members

## Overview
The member management feature. It covers the member list, the member detail
tabs, the create / edit forms, the PIN lifecycle, the archive (soft delete and
restore), the debt list, and the balances view.

## Interface
List and detail:
- `MembersListView` — the member list; props include `members`, `loading`,
  `tenantId`, optional `totalCount`, `emptyVariant`, `hasActiveFilter`,
  `onClearFilter`, `onViewArchived`, `onMemberPinChanged`, and the row
  callbacks `onMemberClick` / `onEdit` / `onSettle` / `onDelete`.
- `MemberRow` — one list row.
- `MemberRowSkeleton` — the loading placeholder; optional `rows` (defaults to
  `5`).
- `MemberListToolbar` — the search/filter toolbar; props `value: MemberFilter`,
  `onChange`.
- `MemberFilter` — the toolbar's filter value.
- `MemberEmptyState` / `MemberEmptyVariant` — the empty state and its variant.
- `MemberActionMenu` — the per-member action menu; props `member`, `tenantId`,
  `onEdit`, `onSettle`, `onDelete`, and optional `variant` (`"table" | "card"`).
- `GuestBadge` — the "guest member" chip; also exports `PinLoginIndicator`.
- `MemberDetailTabs` — the detail tabs; props `member`, `activity`,
  `transfers` (member-scoped history), `events`, `owed`, `owedBy`, optional
  `defaultTab` (`"overview" | "profile" | "activity" | "events"`, default
  `"overview"`), and optional `viewer` (the caller's `{ id, role }`). The
  overview is the member dashboard: KPI tiles, the monthly cash-flow and
  open-balance charts, and every unfinished transfer grouped by counterparty.
- `MemberOverviewTab` — the overview body; props `member`, `transfers`, `owed`,
  `owedBy`, optional `viewer`. When no viewer is passed it resolves the caller
  with `useCurrentTenantMember`; either way the creditor side of a debt (or
  staff) gets a per-debt "email the payment QR" action that opens
  `SettlementQrModal` with `canRequestPayment`. Composes `MemberKpiTiles`, `MemberCashflowChart`,
  `MemberOpenBalanceChart`, `MemberOpenDebtList`, and the recently-settled
  list.
- `MemberKpiTiles` — position tiles; prop `totals: OpenDebtTotals`.
- `MemberCashflowChart` / `MemberOpenBalanceChart` — the time-dimension charts;
  props `data` (`MonthlyFlowDatum[]` / `MonthlyBalanceDatum[]`). Bars show debt
  taken on versus settled per month. The area chart is an **age profile** of
  today's outstanding debt (bucketed by the month it was raised, window older
  debt folded into "older"), not a historical balance line.
- `MemberDebtShareChart` — the proportion chart; prop `share: DebtShare`. A
  donut of the payable balance by counterparty with a percentage legend, or the
  receivable side when nothing is payable. `buildDebtShare` sizes the slices,
  folds the tail into "others", and carries the direction.
- `MemberOpenDebtList` — expandable counterparty groups; props
  `groups: OpenDebtGroup[]`, optional `canRequestPayment(group)` and
  `onRequestPayment(group)` (the list stays presentational; the overview owns
  the modal).
- `useMemberDetailData(tenantId, memberId, enabled)` — the shared loader for
  the side panel and the page; returns `{ data, loading, error }` where `data`
  holds `member`, `transfers`, `owed`, `owedBy`, `activity`, and `events`.
- `MemberDetailHeader` — the detail header.
- `MemberDetailSidePanel` — the side panel that hosts the member detail;
  props `tenantId`, `memberId`, `open`, `onClose`, optional `onEdit` /
  `onDelete`, optional `viewer`.
- `MemberActivityTimeline` — the activity timeline of one member.

Forms and dialogs:
- `CreateMemberForm` — props `tenantId`, `onCreated`, `onClose`.
- `MemberEditForm` — props `tenantId`, `memberId`, `onSaved`, `onClose`; it
  loads the member with `memberApi.getById`, never a page-1 scan.
- `RestoreMemberDialog` — props `tenantId`, `memberId`, `memberName`, `open`,
  `onOpenChange`, `onRestored`.
- `ArchiveSidePanel` — props `tenantId`, `open`, `onOpenChange`, optional
  `onRestored`.
- `DebtListPanel` — props `tenantId`, `memberId`, optional `memberName`,
  `open`, `onOpenChange`.
- `MembersBalancesView` — props `members`, `onSettlePair`.
- `CopyTenantShareLinkButton` — props `tenantId`, optional `className`.
- The shared member form `MemberForm` lives at the components root
  (`frontend/components/MemberForm.tsx`) and is documented in
  [the root contract](../EGM.md) — it is not a members-directory module.

PIN lifecycle:
- `SetPinButton` / `ResetPinButton` — props `tenantId`, `memberId`,
  `memberName`; they are triggers that open the dialogs owned by the PIN
  dialog provider.
- `SetPinDialog` / `ResetPinDialog` — props `tenantId`, `memberId`,
  `memberName`, `onClose`, optional `onChanged`.
- `PinRevealDialog` — props `pin` (null shows no PIN), optional `memberPhone`,
  required `memberName`, `onClose`. The dialog is open when either a PIN or a
  phone number is present; with a phone number only it renders the phone-only
  body.

Subdirectories:
- [API Client](./api/) — the `memberApi`, `settlementApi`, and
  `transferApi` transports.
- [Context](./context/) — the locale provider and the PIN dialog
  provider.
- [Helpers](./helpers/) — the pending-transfer filter and the greedy
  settlement planner.
- [Hooks](./hooks/) — `useMemberDetailData`, the one loader both detail
  surfaces share.
- [Parts](./parts/) — the archive, debt, and member-dashboard sub-components.
- [Types](./types/) — the member, settlement, and activity shapes.
- [UI](./ui/) — the feature's local design-system primitives.

## Invariants
- A member's phone number is their identifier at the group share portal. A
  member without one cannot sign in, so the member form refuses to save
  without it.
- The detail sheet never filters the tenant-wide transfer feed for one member.
  `transferApi.memberHistory` returns that member's window (transfers created
  or settled in the last six months, plus anything still open) in one bounded
  request; `all-pairs` supplies both directions of open debt, and
  `activityApi.list({ actor })` scopes the timeline. Settlements bucket by
  `completed_at`, so the window must include late settlements — a row raised
  months ago and paid yesterday is not new and not open, yet it belongs in
  this month's Settled bar.
- The side panel and the full-page detail render the same dashboard through
  `useMemberDetailData`; a change to one surface's numbers must go through the
  hook, not a local fetch.
- Every unfinished transfer names the expense it was split from
  (`cash_out_title`) and links to `/t/{tenantId}/finance?cashOut={id}`, which
  is how the finance page opens its expense detail sheet. The member sheet
  must not grow a second expense viewer.
- Each transfer row always states `paid / total` and carries its status badge;
  a partially paid row also draws a progress bar from `paid_amount / amount`,
  so "partially paid" is visible as a quantity, not only as a label.
- Recently settled covers both directions: a payment the member made and one
  they received (`completedSettlements`). Filtering by payer hid a creditor's
  receipts from their own sheet. The section previews five rows and reveals
  the rest with "Show more" — it must not drop them from the model.
- The age area chart must never be described as a past balance. `paid_amount`
  has no dated per-transfer events (partial payments arrive through settlement
  batches), so a month-end balance cannot be reconstructed without inventing
  payment dates. It sums **today's** remaining per creation month: a debt
  raised in April and settled in June appears nowhere, and an open April debt
  stays in April rather than being carried forward.
- The proportion ring describes one side only: payables when any exist,
  otherwise receivables. Mixing them would print a total that matches neither
  KPI. Slice size is the remaining amount; the legend is the only place a
  direction sign appears.
- KPI totals come from the open debt pairs. `oweCount` / `receiveCount` count
  that direction's transfers, so "Open transfers" never includes receivables.
- Every `SidePanel` shows its close button unless the caller opts out. The
  button's accessible name comes from `closeLabel` (default `"Close"`), not
  from `ariaLabel` — a panel labelled with an event title must not turn its
  close control into "Close <event title>".
- The PIN dialogs are owned by `MemberPinDialogProvider` **above** the list, not
  by the row that triggers them. A dialog inside the row disappears together
  with the row when the search filters that member out, taking the admin's
  half-typed PIN with it.
- The PIN buttons are triggers only — they say *which* member; the provider
  owns the dialog.
- The plaintext PIN is shown once per issuance and never persisted client-side:
  after creation in `PinRevealDialog` (PIN together with the member's phone
  number), and after a reset in `ResetPinDialog`'s success phase (PIN and a
  copy button; the member's phone number is not shown there — the reset dialog
  does not receive it).
- `totalCount` distinguishes "the tenant has no members" from "the filtered
  list is empty"; the empty-state variant is chosen by the parent from those
  two facts.
- `MemberActionMenu`'s `variant` only changes spacing/alignment (table row
  versus mobile card footer) — the menu's actions and their order are the same
  in both.
- A member row is keyed by the member id, and every row callback receives the
  member id (and, where the UI needs it, the member name).
- The archive is a soft delete: removing a member archives it, and restoring it
  brings the same record back.

## Side Effects
- Issues the member, settlement, and transfer API calls (list, create, update,
  delete, restore, PIN set / reset, debt pairs, settlements).
- `CopyTenantShareLinkButton` fetches the tenant's share link and copies it to
  the clipboard.
- `PinRevealDialog` copies the PIN on request.
- Surfaces failures through the `sonner` toast.
- The side panels animate with GSAP and honour the reduced-motion preference.

## Verification
- Run: `cd frontend && bun test`
