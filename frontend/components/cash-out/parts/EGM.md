# Cash-Out Parts

## Overview
The sub-component layer of the expense (`cash-out`) feature. It splits the
feature into presentational cards (basic info, line items, participants,
settlements, notes, management, summary stats), the two dialogs (transfer
ownership, transfer QR), and the behaviour modules that validate the form,
build its payload, load its members, scroll to the first error, and drive the
detail-panel actions.

## Interface
Cards and dialogs:
- `CashOutBasicInfoCard` — title, category, and date fields.
- `CashOutDetailHeader` — the detail panel's header (title, status, total).
- `CashOutFormActions` — the form's submit / cancel row.
- `CashOutFormNotesCard` — the notes field of the create/edit form.
- `CashOutLineItemsCard` — the line-item editor card.
- `CashOutManagementCard` — the close / cancel / delete management actions.
- `CashOutNotesCard` — the note list of the detail panel.
- `CashOutParticipantsCard` — the participant picker of the form.
- `CashOutSettlementsCard` — the settlement rows of the detail panel.
- `CashOutSummaryStats` — the summary figures of the detail panel.
- `CashOutTransferOwnershipDialog` — the "hand this expense to someone else"
  dialog.
- `CashOutTransferQrDialog` — the settlement QR dialog of a transfer.

Behaviour modules:
- `Translate` — the translator function type used by the action helpers.
- `CashOutDetailActionDeps` — the dependency bag the detail actions need.
- `reloadCashOutDetail` / `refreshCashOutDetail` — reload the detail payload.
- `closeCashOutAction` / `cancelCashOutAction` / `deleteCashOutAction` — the
  lifecycle actions of an expense.
- `addCashOutNoteAction` / `deleteCashOutNoteAction` — note management.
- `transferCashOutOwnershipAction` — hand the expense to another member.
- `approveCashOutTransferAction` / `rejectCashOutTransferAction` — decide on an
  incoming transfer.
- `getCashOutStatusVariant` / `getCashOutStatusColor` /
  `getCashOutTransferStatusColor` — status-to-style mappings.
- `findCashOutMemberName` — resolve a member id to a display name.
- `loadCashOutFormMembers` — load the members the form may pick from.
- `scrollToCashOutFormError` — scroll to and focus the first invalid field.
- `CashOutFormValidation` — the full validation result of the form.
- `validateCashOutForm(params)` — validates payer, line items, and discount.
- `buildCashOutPayload(params)` — builds the API payload of a valid form.

## Invariants
- `validateCashOutForm` returns every piece of validation output in one
  object (`paidByError`, `discountError`, per-line `lineItemErrors` and
  `lineItemMessages`, `hasAnyValidLine`, `hasLineErrors`,
  `firstErroringLineIndex`, `normalizedLineItems`, `total`) so the form never
  has to re-derive the rules.
- The payer is required (`paidByError`), and the discount may not exceed the
  line-item total.
- `normalizedLineItems` are the sanitised line items that may be submitted;
  invalid ones are reported through `lineItemErrors` keyed by line index.
- `buildCashOutPayload` only runs on a validated form — it assembles the
  `CashOutCreate` / `CashOutUpdate` body from the normalised line items and the
  payer.
- The detail actions are dependency-injected: they receive the API client, the
  translator, and the refresh callbacks through `CashOutDetailActionDeps`, so
  they stay testable and never reach for globals.
- Every user-visible string in the actions is produced through the injected
  `Translate` function, never a hard-coded literal.
- The cards are presentational: they receive state and callbacks as props and
  do not fetch data themselves.

## Side Effects
- The action helpers issue the cash-out API calls (close, cancel, delete, note
  add/delete, ownership transfer, transfer approve/reject) and surface failures
  through the `sonner` toast.
- `loadCashOutFormMembers` fetches the tenant's members.
- `scrollToCashOutFormError` scrolls the form container and focuses the first
  invalid field.
- No direct storage writes.

## Verification
- Run: `cd frontend && bun test`
