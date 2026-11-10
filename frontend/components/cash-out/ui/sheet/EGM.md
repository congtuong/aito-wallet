# Sheet

## Overview
Slide-over panel primitive for the expense (`cash-out`) feature, built on the
Base UI `@base-ui/react/dialog` primitives. It renders a side-anchored panel with
a dimmed backdrop, a header/title/description slot, and an optional footer, and
it is the mobile counterpart to the wider `SidePanel` primitive in the members
tree.

## Interface
- `Sheet` — root dialog wrapper (`SheetPrimitive.Root`); owns the open state.
- `SheetTrigger` — element that opens the sheet.
- `SheetClose` — element that closes the sheet.
- `SheetContent` — the panel surface; accepts a `side` anchor and a
  `showCloseButton` flag. It renders the portal and overlay internally;
  `SheetPortal` and `SheetOverlay` are private helpers and are not exported.
- `SheetHeader` — header layout slot.
- `SheetFooter` — footer layout slot.
- `SheetTitle` — accessible title element.
- `SheetDescription` — accessible description element.
- `index.ts` — re-exports the whole module (`export * from './sheet'`).

## Invariants
- The sheet is always anchored to one side of the viewport; the `side` prop
  selects the edge and the content surface must stay inside that edge.
- An accessible title and description are required for dialog semantics — the
  primitive renders them, and callers must supply non-empty text.
- `showCloseButton` defaults to enabled so the panel is always dismissible.
- Styling is composed with `cn`, so caller `className` overrides the defaults.

## Side Effects
- Renders through a React portal into `document.body`, so the sheet escapes the
  parent's stacking and overflow context.
- The Base UI dialog root manages focus trapping, `Escape`-to-close, and the
  `aria-hidden` treatment of the background subtree while open.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
