# Parts

## Overview
The shared component library of the application. It holds the sub-components of
the two large surfaces that other features reuse: the sidebar (brand header,
group selector, nav links, user menu, collapse toggle, footer toggles) and the
copilot panel (desktop panel, mobile sheet and FAB, collapsed rail, header and
body, history toggle), plus the quick-action overlay's forms (expense, member,
top-up, transfer) and its dialog shell.

## Interface
Sidebar:
- `SidebarBrandHeader` — the sidebar's brand block.
- `SidebarGroupSelector` — the tenant / group switcher.
- `SidebarNavLinks` / `SidebarNavItem` — the navigation list and one item.
- `SidebarUserMenu` — the account menu.
- `SidebarCollapseToggle` — the collapse / expand control.
- `SidebarFooterToggles` — the footer toggles (locale, theme).

Copilot panel:
- `CopilotDesktopPanel` — the desktop copilot panel surface.
- `CopilotMobileSheet` — the mobile sheet variant.
- `CopilotMobileFab` — the mobile floating action button.
- `CopilotCollapsedRail` — the collapsed rail affordance.
- `CopilotPanelHeader` — the panel header.
- `CopilotPanelBody` — the panel body.
- `CopilotHistoryToggle` — the session-history toggle.
- `animateDesktopPanel` / `animateMobilePanel` — the panel open/close
  animations.
- `attachHeaderIconHover` / `attachTiltHover` — the hover helpers of the panel
  chrome.

Quick actions:
- `QuickActionOverlayDialog` — the overlay dialog shell.
- `QuickActionHeader` — the overlay's header.
- `QuickActionCardGrid` — the grid of quick-action cards.
- `QuickActionFormPanel` — the panel that hosts a quick-action form.
- `QuickActionExpenseForm` — the quick expense form.
- `QuickActionMemberForm` — the quick add-member form.
- `QuickActionTopupForm` — the quick top-up form.
- `QuickActionTransferForm` — the quick transfer form.

Subdirectories:
- [Quick Action Context](./context/EGM.md) — the overlay's open/mode state.
- [Helpers](./helpers/EGM.md) — the shared `cn` class-name utility.
- [Dropdown Menu](./ui/dropdown-menu/EGM.md) — the dropdown primitive used by the
  sidebar and the notification popover.

## Invariants
- The sidebar's navigation items come from the single source of truth in
  `lib/helpers/nav-config` — the sidebar must not declare its own item list.
- An item is active when the current path equals the item's href or starts
  with it followed by `/`.
- The sidebar's collapse transition is driven by Tailwind (`transition-[width]`
  plus the `w-*` classes on the `<aside>`). GSAP must not tween the width: it
  read layout on every toggle and forced a reflow of every child.
- The copilot panel and the quick-action overlay both have exactly one open
  mode at a time, and the overlay's mode lives in the quick-action context.
- The quick-action forms reuse the feature forms (the expense form, the member
  form) rather than re-implementing their validation.
- The copilot panel's open state is persisted by `components/CopilotSidePanel.tsx`
  through the shared `lib/copilot/copilot-panel` helpers
  (`getInitialCopilotPanelOpen` / `persistCopilotPanelOpen`); the panel parts
  in this directory hold no persistence state.
- Every animation in this directory respects the reduced-motion preference and
  is reverted on unmount. The quick-action form panel is visible without
  motion: GSAP may animate it *from* an offset, but never owns its visible
  state.

## Side Effects
- The quick-action forms issue the member, expense, top-up, and transfer API
  calls and surface failures through the `sonner` toast.
- The copilot panel persists its open state and animates its chrome with GSAP.
- The sidebar reads the current path from `next/navigation` and re-renders the
  active item on navigation.
- No VCS or filesystem writes.

## Verification
- Run: `cd frontend && bun test`
