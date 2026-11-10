# Cash-Out Types

## Overview
Domain type module for the expense (`cash-out`) feature. It declares the
request/response shapes exchanged with the cash-out API plus the note payload
used by the expense detail panel.

## Interface
- `SplitType` — the split mode of a line item (`equal`, `custom`,
  `percentage`).
- `ParticipantScopedLineItemCreate` — a line item payload scoped to its
  participants.
- `CashOutLineItemCreate` — the create/update payload for one line item
  (description, quantity, unit price, discount, split type, participant ids and
  the split maps that apply to the current split type).
- `CashOutLineSplitResponse` — one member's share inside a line item.
- `CashOutLineItemResponse` — a server-side line item with its resolved splits.
- `CashOutCreate` — the create-expense request body.
- `CashOutUpdate` — the update-expense request body.
- `TransferOwnershipRequest` — the body used to hand an expense to another
  member.
- `CashOutResponse` — a server-side expense, including its `line_items`.
- `CashOutMemberShareResponse` — one member's aggregated share of an expense.
- `NoteCreate` — the body for adding a note to an expense.
- `NoteResponse` — a stored note.
- `index.ts` — re-exports the module's types.

## Invariants
- `CashOutLineItemCreate` carries `custom_amounts` only for the `custom` split
  type and `percentages` only for the `percentage` split type; the two maps are
  mutually exclusive (see `buildLineItemSubmission`).
- `participant_ids` must reference member ids that exist in the same tenant.
- `CashOutResponse.line_items[].splits` is the authoritative source for member
  shares; the client never recomputes a share locally and persists it.
- Amounts are integer VND.
- The module is type-only — no runtime values, no logic.

## Side Effects
- None. Pure type declarations.

## Verification
- Run: `cd frontend && bun test`
