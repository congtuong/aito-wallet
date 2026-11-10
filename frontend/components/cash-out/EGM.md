# Cash-Out

## Overview
The expense (`cash-out`) feature. It owns the creation and editing of an
expense with its line items and splits, the detail panel that shows an expense
with its participants, settlements, and notes, and the validation rules that
guard both.

## Interface
- `CashOutDetailPanel` — the read-mostly detail view of one expense (header,
  summary stats, participants, settlements, notes, management actions).
- `CashOutDetailPanelProps` — the props contract.
- `LineItemValidation` — the per-line-item validation result.
- `validateLineItems(lineItems)` — validates every line item of the form.
- `validateDiscount(discountAmount, total, message)` — validates the discount
  against the line-item total.

Subdirectories:
- [Context](./context/EGM.md) — the session / auth provider.
- [Helpers](./helpers/EGM.md) — the pure line-item and share helpers.
- [Parts](./parts/EGM.md) — the cards, dialogs, and form behaviour modules.
- [Types](./types/EGM.md) — the request/response shapes.
- [UI](./ui/EGM.md) — the feature's local card and sheet primitives.

## Invariants
- An expense is always a set of line items plus a payer; the payer is required
  and every line item needs a description, a positive quantity and unit price,
  and at least one participant.
- A custom split's amounts must sum exactly to the line total, and a
  percentage split must sum exactly to `100` — both are enforced by
  `getLineItemValidationError` before the form submits.
- The discount may not exceed the line-item total.
- The line-item shape is the single contract shared by the form, the helper
  layer, and the API payload builder; the three must not drift.
- The detail panel and the form render the same amounts — the detail panel
  never recomputes a share that the API already returned.
- `CashOutDetailPanel` owns the detail lifecycle (close, cancel, delete, note
  management, ownership transfer, transfer approval) through the injected
  action helpers, so those flows stay testable in isolation.

## Side Effects
- Issues the cash-out API calls: load, create, update, close, cancel, delete,
  add note, delete note, transfer ownership, approve / reject a transfer.
- Surfaces failures through the `sonner` toast.
- The detail panel animates its content with GSAP and honours the
  reduced-motion preference.

## Verification
- Run: `cd frontend && bun test`
