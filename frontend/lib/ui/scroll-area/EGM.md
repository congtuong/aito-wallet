# ScrollArea

## Overview

A scrollable region built on `@base-ui/react/scroll-area`. It renders a styled viewport with a custom scrollbar and a corner element, matching the design-system look rather than the browser default.

## Interface

- `ScrollArea` — the scroll container; wraps `ScrollAreaPrimitive.Root` and renders the viewport, the scrollbar, and the corner (`scroll-area.tsx`).
- `ScrollBar` — the styled scrollbar and its thumb; `orientation` defaults to `"vertical"` (`scroll-area.tsx`).
- `export * from './scroll-area'` — the package barrel (`index.ts`).

## Invariants

- `ScrollArea` renders a viewport, a `ScrollBar`, and a `ScrollAreaPrimitive.Corner` — the corner must stay mounted or the scrollbar will not meet the viewport edge correctly.
- The viewport always carries `size-full` and inherits the root's border radius (`rounded-[inherit]`); overriding either breaks the scroll clipping.
- `ScrollBar` defaults to `orientation="vertical"` and must be told `"horizontal"` explicitly for horizontal regions.
- `cn()` from `@/components/parts/helpers/utils` merges the caller's `className` after the base classes, so a caller can override a base utility but the layout-critical classes above still apply.
- The base-UI props are spread through untouched (`...props`), so any primitive prop the underlying library supports remains available.
- `data-slot` attributes (`scroll-area`, `scroll-area-viewport`, `scroll-area-scrollbar`) are part of the public styling contract — CSS and tests key off them.

## Side Effects

- None beyond the DOM the primitive renders. No network calls, no storage access, no timers.
- The scrollbar's visibility and the viewport's scroll position are managed by the underlying base-UI primitive, not by this module.

## Verification

- Run: `cd frontend && bun test`
