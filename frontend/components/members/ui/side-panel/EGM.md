# SidePanel

## Overview
Responsive slide-over panel primitive for the members feature. On desktop it is
a right-side panel with a translucent blurred surface; on mobile it collapses to
a full-width bottom sheet. It owns the enter/exit animation, the backdrop, the
body scroll lock, and `Escape`-to-close.

## Interface
- `SidePanelProps` — `open`, `onClose`, `children`, optional `showCloseButton`
  (default `true`), optional `showBackdrop` (default `true`), optional
  `ariaLabel`, optional `className`.
- `SidePanel` — the panel component.
- `SidePanelHeader`, `SidePanelTitle`, `SidePanelDescription` — the panel's
  header, title and description slots.

## Invariants
- The panel stays mounted while `open` is true **and** while the exit animation
  is in flight, so the close transition can play before the nodes unmount.
  `mounted` is synced through an effect, never through a `setState` during
  render (React 19 drops render-phase updates in concurrent paths).
- Width comes from the `--side-panel-width` CSS variable in `globals.css`; the
  panel must not hard-code a width, so a single CSS override resizes every
  panel in the app.
- `showBackdrop` defaults to `true`; clicking the backdrop or pressing
  `Escape` invokes `onClose`.
- The desktop and mobile layouts are separate layouts, not a width variant —
  mobile must render as a bottom sheet.
- Callers should pass `ariaLabel` so the panel region carries an accessible
  name; the prop is optional, and when it is omitted the region has no
  `aria-label` (the close button then falls back to `aria-label="Close"`).

## Side Effects
- Renders through a React portal into `document.body`.
- Locks `document.body` scroll while the panel is open and restores it on
  close.
- Drives a GSAP slide-in / slide-out timeline on the panel and backdrop
  elements; the timeline is reverted on unmount.
- Traps focus while open and returns focus to the previously focused element on
  close.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
