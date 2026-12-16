# Components

## Overview
The root of the CourtPay component tree. This directory holds the
cross-feature components that the app routes compose directly — the provider
composition, the sidebar, the notification popover, the copilot surfaces, the
quick-action overlay, and the shared forms (`CashOutForm`, `RecurringCashOutForm`,
`MemberForm`, `LineItemsForm`).

Below it, each feature folder owns a whole slice of its domain — its components
plus its `api/`, `types/`, `ui/`, `helpers/`, `hooks/` and `context/` — so a
module lives in the feature that uses it rather than in a shared bag.

## Interface
Providers and chrome:
- `AppProviders` — the root provider composition (theme → locale → auth).
- `AppSidebar` — the desktop sidebar; props `AppSidebarProps` (`tenantId`,
  `tenant`, `tenants`, `user`, `onLogout`, `isCollapsed`, `onToggleCollapse`).
- `NotificationPopover` — the cross-app notification entry point; props
  `tenantId?`, `isCollapsed?`.
- `QuickActionOverlay` — the central quick-action surface; props `tenantId?`,
  `onSuccess?`.
- `DebtGraph` — the debt visualisation; props `debts: DebtEntry[]`.
- `BalanceBadge` — the balance/debt/credit chip; props `balance`,
  `remainingDebt?`, `credit?`.

Copilot:
- `CopilotChat` — the CopilotKit chat surface; props `tenantId?`, `memberId?`,
  `variant?: 'panel' | 'page'`.
- `CopilotSidePanel` — the tenant-aware copilot side panel; props `tenantId?`.
- `CopilotSessionManager` — the copilot session list; props `tenantId?`,
  `onSelect?`.
- `CopilotKitBoundary` — lazily mounts the authenticated CopilotKit provider
  around one copilot surface (panel, island, chat page); it waits for the
  chunk instead of wrapping already-rendered children, so the surrounding
  subtree never remounts.
- `CopilotKitWithAuth` — the CopilotKit provider wired to the session token.
- `DynamicIslandCopilot` — the floating copilot trigger/input; props
  `tenantId?`. The wrapper is media-query-gated and lazy-loads
  `DynamicIslandCopilotInner` (the CopilotKit hook surface) behind
  `CopilotKitBoundary`.

Forms:
- `CashOutForm` — the core expense create/edit form; props `CashOutFormProps`.
- `RecurringCashOutForm` — the recurring expense form; props
  `RecurringCashOutFormProps`.
- `MemberForm` — the member create/edit form; props `MemberFormProps`.
- `LineItemsForm` — the line-item editor; props `LineItemsFormProps`, and
  re-exports the `LineItemFieldErrors` type.
- `MemberSelector` — the member dropdown; props `tenantId`, `value?`,
  `onChange`, optional `label` / `error`.

Misc:
- `Mermaid` — the Mermaid diagram renderer; props `MermaidProps`.
- `LocaleToggle` — the language switch; props `isCollapsed?`.
- `ThemeToggle` — the theme switch; props `isCollapsed?`.
- `PreferenceDock` — the compact locale + theme dock.

Subdirectories:
- [Activity](./activity/) - The tenant audit feed and its API client.
- [Auth](./auth/) - The Google sign-in entry point.
- [Bank Configs](./bank-configs/) - The searchable bank picker and its types.
- [Cash-Out](./cash-out/) - The expense feature: detail panel, validation, helpers, types, and local primitives.
- [Copilot](./copilot/) - The copilot tool renderers and their payload helpers.
- [Dashboard](./dashboard/) - The dashboard cards and charts.
- [Events](./events/) - The event calendar, voting, and event-to-expense conversion.
- [Finance](./finance/) - The finance hub: ledger views, settle tab, recurring tab, activity tab.
- [Forms](./forms/) - The cross-feature form inputs and line-item parts.
- [Landing](./landing/) - The public landing page and its sections.
- [Layouts](./layouts/) - The public/onboarding split layout.
- [Members](./members/) - Member list, detail, PIN lifecycle, archive, and balances.
- [Motion](./motion/) - The shared motion primitives and the reduced-motion hook.
- [Notifications](./notifications/) - Notification detail, action dispatch, and handlers.
- [Onboarding](./onboarding/) - The Telegram group-link onboarding step.
- [Parts](./parts/) - The shared sidebar, copilot panel, and quick-action components.
- [Settings](./settings/) - The user- and group-scoped settings surfaces.
- [Share](./share/) - The public share portal's lockout notice and countdown.
- [Transactions](./transactions/) - Transaction history, forms, and the QR flows.

## Invariants
- `AppProviders` is the single provider composition for the application: the
  theme provider wraps the locale provider, which wraps the auth provider. A
  route must not mount a second auth provider.
- **Every sheet and dialog exposes a visible close control.** On a phone the
  surface is full-bleed and the backdrop is not tappable, so dismissal must
  not depend on clicking outside. `SidePanel`, `SlideOver`, the cash-out
  `SheetContent` and `finance/ui/dialog` all render one by default, placed
  outside the scrolling content so it stays reachable; opt out only when the
  content supplies its own. Content rendered *inside* an existing dialog
  must not open a second dialog: `SimpleTransferQrModal` renders
  `QrModal embedded`, so the host's close button dismisses the flow
  instead of an inner dialog whose callback is a no-op.
- A component belongs to the feature that uses it. A module needed by two
  features goes into the feature that owns the domain (or into `parts/` when it
  is genuinely shared chrome) — never into a generic shared bag.
- The sidebar's navigation items come from `lib/helpers/nav-config`; the
  sidebar must not declare its own item list, and an item is active when the
  current path equals the href or starts with it followed by `/`.
- The sidebar's collapse is a Tailwind width transition, not a GSAP tween —
  animating the width forced a reflow of every child on every toggle.
- The copilot provider is loaded lazily by `CopilotKitBoundary` around the
  copilot surface only. The boundary renders its fallback until the dynamic
  import resolves, then mounts both the provider and its children together;
  it must never wrap the app shell or a whole page, because React would
  unmount and remount that subtree when the provider element appears.
- `CopilotKitWithAuth` attaches the session bearer token and the
  `X-Tenant-Id` header to every copilot request; the tenant id is therefore
  always tenant-scoped on the wire.
- `CashOutForm` owns its form state and its validation but **not** the
  submission: it calls the parent's `onSubmit` with the validated payload.
  The same rule holds for `RecurringCashOutForm` and `MemberForm`.
- The expense forms validate before they submit — the payer is required, every
  line item needs a description, a positive quantity and unit price, and at
  least one participant, a custom split must sum to the line total, and a
  percentage split must sum to `100`.
- `MemberForm` refuses to save a member without a phone number: the phone is
  the member's identifier at the group share portal.
- `MemberSelector` resolves the selected member's id against the fetched list
  and exposes an accessible name through the trigger id.
- Amounts are integer VND and are rendered through the shared formatter; a
  component in this directory must not inline a currency format.
- Every animation in this directory honours the reader's reduced-motion
  preference, and a GSAP timeline is reverted on unmount.

## Side Effects
- `AppProviders` mounts the auth provider, which reads and writes the session
  tokens in `localStorage` and calls the auth endpoints.
- `NotificationPopover` polls the notification API, marks notifications read,
  and animates the dropdown.
- `QuickActionOverlay` fetches every member page plus the caller's own
  membership (`members/me`), and performs the expense, member, top-up, and
  transfer requests of the selected quick action.
- `MemberSelector` fetches the tenant's members.
- `CopilotChat` registers the copilot actions and the default tool renderer
  with CopilotKit and opens a copilot session.
- `DynamicIslandCopilot` appends messages to the copilot chat.
- `CopilotSidePanel` persists the panel's open state and animates the panel
  chrome with GSAP.
- `AppSidebar` reads the current path from `next/navigation` and re-renders
  the active nav item.
- `Mermaid` renders the diagram in the browser and resolves the theme tokens
  out of the CSS cascade.
- `DebtGraph`, `LineItemsForm`, and the copilot surfaces animate with GSAP.
- Failures surface through the `sonner` toast.

## Verification
- Run: `cd frontend && bun test`
