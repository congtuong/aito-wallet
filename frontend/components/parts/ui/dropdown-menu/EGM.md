# DropdownMenu

## Overview
Dropdown menu primitive used by the shared `parts` tree — the sidebar user menu,
the group selector, the notification popover, and the member action menu all
compose it. It wraps `@radix-ui/react-dropdown-menu` and applies the shared
surface styling to every part.

## Interface
- `DropdownMenu` — the Radix `DropdownMenu.Root` re-export.
- `DropdownMenuTrigger` — the element that opens the menu.
- `DropdownMenuContent` — the popover surface.
- `DropdownMenuItem` — a menu row.
- `DropdownMenuCheckboxItem` — a toggleable menu row.
- `DropdownMenuRadioItem` — a mutually-exclusive menu row.
- `DropdownMenuLabel` — a non-interactive section label.
- `DropdownMenuSeparator` — a visual divider.
- `DropdownMenuShortcut` — the trailing keyboard-hint slot.
- `DropdownMenuGroup` — groups related items.
- `DropdownMenuPortal` — renders the menu in a portal.
- `DropdownMenuSub` — a nested submenu root.
- `DropdownMenuSubTrigger` — the row that opens a submenu.
- `DropdownMenuSubContent` — the nested submenu surface.
- `index.ts` — re-exports the module (`export * from './dropdown-menu'`).

## Invariants
- Every part keeps Radix's ARIA wiring and keyboard handling: the styled parts
  are forward-ref wrappers over the corresponding Radix primitive, and the
  structural parts (`DropdownMenu`, `DropdownMenuTrigger`, `DropdownMenuGroup`,
  `DropdownMenuPortal`, `DropdownMenuSub`) are re-exported from Radix unchanged.
  `DropdownMenuShortcut` is a plain presentational span.
- `DropdownMenuContent` must be rendered inside a `DropdownMenu` root; items
  outside a menu root are invalid.
- Menu items are keyboard reachable in DOM order; the visual order must match
  the tab order.
- `DropdownMenuShortcut` is presentational (a trailing `<span>`) and must not
  contain interactive elements.
- `className` is merged through `cn` for every part.

## Side Effects
- Radix handles focus management, `Escape`-to-close, and typeahead inside the
  menu.
- The content is portalled by default, so it is not clipped by ancestor
  overflow.
- No network calls, no storage writes.

## Verification
- Run: `cd frontend && bun test`
