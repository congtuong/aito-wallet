<!-- Parent: ../../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# (app) Route Group — Authenticated Pages

## Purpose

Route group for authenticated application flows. The layout provides auth guarding, tenant-aware sidebar navigation, mobile navigation, quick actions, notification access, copilot session providers, and optional Copilot side-panel UI. It includes top-level pages (`guide`, `join`, global `notifications`, `profile`) plus tenant-scoped workflows under `t/[tenantId]/`.

## Key Files

| File                     | Description                                                                                                                                                                                                                                                                                                                      |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `layout.tsx`             | Authenticated shell — wraps children with `QuickActionProvider` and `CopilotSessionProvider`, guards unauthenticated users, loads tenants, persists last tenant, renders `AppSidebar`, mobile header, `QuickActionOverlay`, `NotificationPopover`, `LocaleToggle`, `ThemeToggle`, `CopilotSidePanel`, and `DynamicIslandCopilot` |
| `guide/page.tsx`         | Product guide page — animated onboarding/education page using GSAP and Mermaid diagrams                                                                                                                                                                                                                                          |
| `join/page.tsx`          | Join-group page — invite-code workflow using `tenantApi.join()`                                                                                                                                                                                                                                                                  |
| `notifications/page.tsx` | Global notifications center — paginated notifications with action rendering and unread filtering                                                                                                                                                                                                                                 |
| `profile/page.tsx`       | Profile page — user details, bank account configuration, and webhook secret management                                                                                                                                                                                                                                           |

## Subdirectories

| Directory       | Purpose                                                                                                                                     |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `t/[tenantId]/` | Tenant-scoped routes for dashboard, finance, debts, members, recurring flows, notifications, settings, chat, and cash-out detail/edit pages |

### Tenant-Scoped Pages (`t/[tenantId]/`)

| File                           | Description                                                                                                             |
| ------------------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| `page.tsx`                     | Redirect shim to `/t/[tenantId]/dashboard`                                                                              |
| `dashboard/page.tsx`           | Main tenant dashboard — hero, quick actions, summary cards, attention state, and recent cash-outs                       |
| `activity/page.tsx`            | Activity feed — chronological member / cash-out / event events for the tenant                                           |
| `calendar/page.tsx`            | Calendar view — month grid of events with filter chips and day-panel side drawer                                        |
| `events/page.tsx`              | Events hub — list / calendar toggle, create event dialog, settle-all flow                                               |
| `finance/page.tsx`             | Finance hub — tabbed expenses/payments/transfers/audit log with settlement QR support                                   |
| `debts/page.tsx`               | Debt registry — summary cards, filters, debt pairs, settlement-batch flows, and QR settlement actions                   |
| `members/page.tsx`             | Member directory — searchable members list with balances and PIN reset actions                                          |
| `members/new/page.tsx`         | Member creation page — supports linked and ghost-member creation via `MemberForm`                                       |
| `members/[memberId]/page.tsx`  | Member detail — profile / activity / transfers / events / settle tabs in a side panel                                   |
| `members/archive/page.tsx`     | Archived members — restore + permanent-delete actions                                                                   |
| `cash-outs/[id]/page.tsx`      | Cash-out detail — line items, shares, notes, transfer/payment actions, approvals, and status management                 |
| `cash-outs/[id]/edit/page.tsx` | Cash-out edit page with authorization checks and `CashOutForm`                                                          |
| `recurring/page.tsx`           | Recurring expense management — list, create dialog, toggle, delete, pagination                                          |
| `recurring/[id]/edit/page.tsx` | Recurring expense edit page                                                                                             |
| `notifications/page.tsx`       | Tenant-scoped notifications center with action handlers                                                                 |
| `settings/page.tsx`            | Tenant settings — group metadata, invite code, AI provider configuration, Telegram integration, and danger zone actions |
| `chat/page.tsx`                | Tenant copilot chat page with session manager                                                                           |

> Note: ghost-member share routes (`share`, `share/dashboard`, `share/events/[id]`) live
> under `app/(public)/t/[tenantId]/share/`, NOT here — they are unauthenticated.

## For AI Agents

### Working In This Directory

- Most pages are Client Components; `t/[tenantId]/page.tsx` is a small server-side redirect page
- The layout derives `tenantId` from `usePathname()` and persists it via `lib/context/storage.ts`
- Sidebar/mobile nav currently expose 5 items: Dashboard, Finance, Community, Settings, and Guide
- Copilot features are only shown when a valid tenant is loaded and `shouldShowCopilotPanel(pathname)` returns true
- New tenant-scoped pages should live under `t/[tenantId]/` and be reflected in navigation only if they are first-class destinations

### Testing Requirements

- Test auth guard redirect behavior in the layout
- Test tenant loading and last-tenant persistence behavior
- Test mobile navigation and sidebar links resolve with the current tenant ID
- Test finance/debts/notifications pages handle pagination and action states correctly
- Test member creation/edit flows, including ghost-member scenarios
- Test settings/profile side effects such as bank config and webhook/Telegram actions

### Common Patterns

- **Tenant-aware layout**: tenant metadata is loaded in the layout and shared down via route context/UI props
- **Paginated lists**: many pages use `usePaginatedData()` plus `PaginationControls`
- **Action overlays**: quick actions are centralized in `QuickActionOverlay` via `useQuickAction()`
- **Copilot composition**: `CopilotSessionProvider` + `CopilotKitBoundary` wrap the authenticated experience
- **GSAP page chrome**: entrance animations are common in guide, dashboard, finance, debts, and profile pages

## Dependencies

### Internal

- `../../lib/context/auth.tsx` — auth state and logout
- `../../lib/api.ts` — tenant, member, finance, payment, recurring, AI, Telegram, notification, and ghost-aware APIs
- `../../lib/context/storage.ts` — last-tenant persistence
- `../../lib/copilot/copilot-panel.ts` — side-panel visibility rules
- `../../lib/context/copilot-session-context.tsx` — copilot session state
- `../../lib/hooks/use-paginated-data.ts` — paginated list state
- `../../components/` — `AppSidebar`, `NotificationPopover`, `QuickActionOverlay`, `CopilotSidePanel`, `DynamicIslandCopilot`, `CopilotSessionManager`, `Mermaid`, `BankSelector`, `MemberForm`, `CashOutForm`, `RecurringCashOutForm`, `BalanceBadge`, `PortfolioSummaryCards`, `SimpleTransferQrModal`, `SettlementQrModal`

### External

| Package           | Purpose                                                 |
| ----------------- | ------------------------------------------------------- |
| `next/navigation` | routing, redirects, pathname, params                    |
| `sonner`          | toast feedback                                          |
| `gsap`            | page and component animations                           |
| `mermaid`         | guide diagram rendering                                 |
| `qrcode`          | payment QR generation on share/settlement-related flows |
| `lucide-react`    | UI icons                                                |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
