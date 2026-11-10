# Forms

## Overview
The cross-feature form primitives. They hold the reusable inputs shared by the
expense form, the transfer form, and the quick actions: the amount input, the
member picker, and the split editor.

## Interface
- `AmountInput` — the VND amount field.
- `MemberPicker` — the member selector; props `members`, `selected: Set<string>`,
  `onToggle(id)`, optional `cols`; exports `MemberOption`.
- `SplitEditor` — the equal / exact / percent / shares split editor; exports
  `SplitMember`.
- `LineItemFieldErrors` — the per-field error shape of a line item (re-exported
  by the root `LineItemsForm`).
- `index.ts` — the barrel that re-exports `AmountInput`, `MemberPicker`, and
  `SplitEditor`.
- Subdirectories:
  - [Helpers](./helpers/EGM.md) — the numeric-input helpers.
  - [Parts](./parts/EGM.md) — the line-item sub-components and update helpers.

## Invariants
- A numeric field never stores a non-digit. Free-text numeric inputs use the
  shared `numeric-input` helpers (`digitsOnly` / `numericInputChange`);
  `AmountInput` uses a native `type="number"` control and commits
  `Math.floor(Number(raw))`, so its value is always an integer.
- `MemberPicker` works with `MemberOption` values — the member id and the
  display name — and holds multi-selection as a `Set<string>` of ids; each tile
  toggles its id through `onToggle(id)`. There is no single-value `onChange`.
- `SplitEditor` edits one member's share in a splits record: it takes
  `(members, mode, splits, amount, onChange)` and emits a new splits record,
  never mutating the one it was given.
- The three primitives are the only form inputs shared across features; a
  feature-local duplicate would break the shared validation behaviour.
- The three primitives are fully controlled and hold no internal state of their
  own — not even a transient input buffer.

## Side Effects
- None. The primitives are pure inputs; the parent owns the submission.

## Verification
- Run: `cd frontend && bun test`
