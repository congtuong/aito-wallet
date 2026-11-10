# Cash-Out Helpers

## Overview
Pure domain helpers for the expense (`cash-out`) feature. They own the line-item
shape, the line-item <-> API conversions, the split validation rules, and the
per-member share roll-up. Every function here is side-effect free so the same
logic can run in the form, in the detail panel, and in tests.

## Interface
- `createEmptyLineItem(defaultParticipantIds?)` — builds a blank
  `CashOutLineItemCreate` (description empty, quantity `1`, unit price `0`,
  discount `0`, split type `equal`, participants copied from the argument).
- `createLineItemFromResponse(lineItem)` — converts a server
  `CashOutLineItemResponse` into the editable `CashOutLineItemCreate` shape and
  infers the split type from the returned shares.
- `buildLineItemSubmission(lineItem)` — normalises a line item into the payload
  sent to the API.
- `getLineItemValidationError(lineItem)` — returns the first validation error
  message, or `null` when the line item is valid.
- `calculateLineItemsTotal(items)` — sums `quantity * unit_price - discount`
  across line items.
- `getCashOutMemberShares(cashOut)` — rolls the per-line splits up into one
  share per member.
- `getLineItemParticipantIds(lineItem)` — the member ids that participate in a
  line item.
- `findCurrentTenantMember(members, ...)` — resolves the member record that
  corresponds to the signed-in user inside a tenant.

## Invariants
- `createEmptyLineItem` copies the participant list (`[...ids]`) instead of
  aliasing the caller's array, so mutating one line item cannot leak into the
  next.
- `createLineItemFromResponse` only attaches `custom_amounts` when the inferred
  split type is `custom`; for a `custom` split the stored shares are grossed up
  to the line total before being handed to the form.
- `buildLineItemSubmission` de-duplicates `participant_ids`
  (`Array.from(new Set(...))`) and only includes `custom_amounts` /
  `percentages` for the split type that actually applies.
- `getLineItemValidationError` enforces, in order: a non-empty description;
  quantity and unit price strictly greater than zero; at least one participant;
  custom amounts summing exactly to `quantity * unit_price`; percentages summing
  exactly to `100`.
- `calculateLineItemsTotal` treats a missing `discount_amount` as `0`.
- `getCashOutMemberShares` accumulates shares per member id across every line
  item and every split, so a member appearing on several line items ends up
  with one combined share.
- All helpers are pure: they never mutate their arguments and never read
  `Date.now()`, the DOM, or the network.

## Side Effects
- None. Pure functions over plain data.

## Verification
- Run: `cd frontend && bun test`
