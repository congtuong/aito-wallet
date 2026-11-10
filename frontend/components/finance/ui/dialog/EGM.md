# Dialog

## Overview
Modal dialog primitive shared by the finance feature. It is a hand-rolled
composite (not a vendor wrapper): `Dialog` clones its children and injects the
`open` / `onOpenChange` pair, and the remaining parts are forwarded refs over
Radix-style sub-components with a `createPortal` content layer.

## Interface
- `DialogProps` — `open?`, `onOpenChange?`, `children`.
- `DialogTriggerProps` — button attributes plus `asChild` and `onOpenChange`.
- `DialogContentProps` — content-surface attributes.
- `Dialog` — root; clones its element children with `open` and `onOpenChange`.
- `DialogTrigger` — opens the dialog; renders a `Slot` when `asChild` is set.
- `DialogContent` — the modal surface, portalled to `document.body`.
- `DialogHeader` — header layout slot.
- `DialogTitle` — accessible title element.
- `DialogDescription` — accessible description element.
- `DialogFooter` — footer layout slot (cancel / confirm actions).
- `index.ts` — re-exports the module (`export * from './dialog'`).

## Invariants
- `Dialog` is a controlled component: it never owns the open state, it only
  forwards `open` and `onOpenChange` to its children.
- `DialogContent` is always portalled, so the modal is never clipped by an
  ancestor's `overflow` or `transform`.
- A dialog must render exactly one `DialogTitle` and one `DialogDescription`
  so screen readers announce the dialog correctly.
- All slot components are presentational and spread native props.
  `DialogTrigger`, `DialogContent`, `DialogTitle` and `DialogDescription`
  additionally forward refs; `DialogHeader` and `DialogFooter` are layout-only
  wrappers and do not.
- `DialogFooter` lays out actions on the trailing edge; destructive actions are
  expected to be supplied by the caller with destructive button styling.

## Side Effects
- Renders into a React portal on `document.body`.
- The open dialog exposes the panel with `role="dialog"` and
  `aria-modal="true"`, traps Tab inside the panel and restores focus to the
  trigger on close.
- Closes on `Escape` and on backdrop click through the `onOpenChange` callback.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
