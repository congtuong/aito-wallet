# Select

## Overview
Dropdown select primitive used by the transactions, members, and settings
features. It wraps `@radix-ui/react-select` and provides the shared surface
styling for the trigger, the scroll buttons, the content list, labels, items,
and separators.

## Interface
- `Select` — the Radix `Select.Root` re-export; owns the selected value.
- `SelectGroup` — groups related items.
- `SelectValue` — renders the selected value / placeholder.
- `SelectTrigger` — the control that opens the listbox.
- `SelectContent` — the portalled listbox surface.
- `SelectLabel` — a group label.
- `SelectItem` — one selectable option.
- `SelectSeparator` — a visual divider between groups.
- `SelectScrollUpButton` — the "scroll up" affordance.
- `SelectScrollDownButton` — the "scroll down" affordance.
- `index.ts` — re-exports the module (`export * from './select'`).

## Invariants
- The component renders a real listbox button so the control has an accessible
  name, a role, and keyboard interaction without extra wiring.
- `SelectValue` must be present inside `SelectTrigger`, otherwise the trigger
  shows no value and no placeholder.
- An item's `value` must be a non-empty string; the empty string is reserved
  for "no selection".
- `SelectItem` children must be plain text — Radix does not allow arbitrary
  interactive nodes inside an option.
- The selected state (`data-[state=checked]`) is defined by the base classes.
- `className` is merged through `cn` for each part.

## Side Effects
- Radix manages the open state, the `aria-expanded` / `aria-activedescendant`
  wiring, and typeahead inside the listbox.
- The content is portalled so it is not clipped by ancestor overflow.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
