# Forms Parts

## Overview
The cross-feature form primitives. They hold the line-item editor's sub-parts —
the card, its header fields, the participant picker, and the split-type switch —
plus the pure update helpers and the translator contract that back them.

## Interface
- `LineItemCard` — one line-item card; composes the other line-item parts.
- `LineItemHeaderFields` — the description / quantity / unit-price fields.
- `LineItemParticipants` — the participant selection for a line item.
- `LineItemSplitType` — the equal / custom / percentage switch.
- `FormTranslator` — the translator function type for the form parts.
- `updateLineItem(items, index, field, value)` — replaces a single field of the
  line item at `index`.
- `updateLineItemSplitValue(items, index, splitField, memberId, value)` — writes
  a custom amount or percentage for one member.
- `updateLineItemSplitType(items, index, splitType)` — switches the split mode
  and clears the maps that no longer apply.
- `toggleLineItemParticipant(items, index, memberId)` — adds or removes a
  participant.

## Invariants
- All four update helpers are **immutable**: they return a new array and a new
  line-item object for the affected index, and leave the other entries
  untouched.
- `updateLineItemSplitType` clears `custom_amounts` when the new split type is
  not `custom`, and clears `percentages` when it is not `percentage`, so the two
  maps are never both populated or both stale.
- `toggleLineItemParticipant` adds the member id when it is absent and removes
  it when it is present — the toggle is idempotent in effect.
- The participant list of a line item is de-duplicated before submission (see
  `buildLineItemSubmission`), so the helpers may produce duplicates that the
  submission layer cleans up.
- `LineItemSplitType` offers exactly the split types of the `SplitType` union;
  adding one must update the cash-out types and the validation rules too.
- The parts are presentational and fully controlled — they emit changes through
  callbacks and hold no line-item state of their own.

## Side Effects
- None. The helpers are pure; the parts only call the parent's change
  callback.

## Verification
- Run: `cd frontend && bun test`
