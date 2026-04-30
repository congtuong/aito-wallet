<!-- Parent: ../../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# (app) Route Group — Authenticated Pages

## Purpose

Route group for all authenticated pages. The `layout.tsx` provides a sidebar navigation layout with auth guard (redirects to `/login` if not authenticated), featuring `AppSidebar` for navigation, `CopilotSidePanel` for AI assistant, `DynamicIslandCopilot` as a floating trigger, and `NotificationPopover` for unread notifications. Nav items are consolidated to 4: Dashboard, Finance, Community, and Settings. The nested pages handle tenant-scoped operations: dashboard, finance hub (expenses, payments, transfers, audit log), debt registry, members, recurring expenses, reports, notifications, AI copilot chat, settings, and profile.

## Key Files

| File               | Description                                                                                                                                                                                                                                                                                                                                                                                                                          |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `layout.tsx`       | Authenticated layout — `AppSidebar` with tenant switcher and 4 nav items (Dashboard, Finance, Community, Settings), `CopilotSidePanel` for AI assistant, `DynamicIslandCopilot` floating trigger, `NotificationPopover` for unread notifications. Mobile hamburger dropdown menu, user info dropdown with logout. Extracts `tenantId` from pathname via regex to build navigation links. Redirects unauthenticated users to `/login` |
| `join/page.tsx`    | Join group page — form to enter an invite code and join an existing tenant via `tenantApi.join()`                                                                                                                                                                                                                                                                                                                                    |
| `profile/page.tsx` | User profile page — displays user info (name, email, phone) from `useAuth()`                                                                                                                                                                                                                                                                                                                                                         |

## Subdirectories

| Directory       | Purpose                                                                                        |
| --------------- | ---------------------------------------------------------------------------------------------- |
| `t/[tenantId]/` | Tenant-scoped pages — all routes below `t/:tenantId/` operate within a specific tenant context |

### Tenant-Scoped Pages (`t/[tenantId]/`)

| File                           | Description                                                                                        |
| ------------------------------ | -------------------------------------------------------------------------------------------------- |
| `page.tsx`                     | Tenant dashboard — overview of the selected tenant                                                 |
| `dashboard/page.tsx`           | Dedicated dashboard — detailed tenant dashboard with summary cards, charts, and recent activity    |
| `finance/page.tsx`             | Consolidated finance hub — tabbed interface with Expenses, Payments, Transfers, and Audit Log tabs |
| `debts/page.tsx`               | Debt registry — summary cards, status tabs, debt list with QR settle support                       |
| `members/page.tsx`             | Member list — all members with balances using `BalanceBadge`                                       |
| `members/new/page.tsx`         | Add member — form to create new member (can be ghost member without user account)                  |
| `members/[id]/edit/page.tsx`   | Edit member — form to update existing member details                                               |
| `cash-outs/[id]/page.tsx`      | Cash out detail — view single cash out with notes, status actions (close/cancel)                   |
| `cash-outs/[id]/edit/page.tsx` | Edit cash out — form to update an existing cash out with line items and split management           |
| `recurring/page.tsx`           | Recurring expense management — list, create, toggle active/inactive                                |
| `recurring/[id]/edit/page.tsx` | Edit recurring — form to update an existing recurring expense                                      |
| `reports/page.tsx`             | Reports — summary charts, monthly breakdown (Recharts), debt graph, CSV export                     |
| `settings/page.tsx`            | Group settings — tenant name, invite code display, leave/delete group                              |
| `notifications/page.tsx`       | Notification center — list all notifications with read/unread status and action handling           |
| `chat/page.tsx`                | AI copilot chat — conversational interface via CopilotKit for expense management and queries       |

## For AI Agents

### Working In This Directory

- All pages are Client Components (`'use client'`) — they use `useAuth()`, `useRouter()`, or React hooks
- `tenantId` is extracted from the URL via `useParams()` or from pathname regex in layout
- The layout provides sidebar navigation with 4 items (Dashboard, Finance, Community, Settings)
- Navigation items are dynamically built using the current `tenantId` extracted from pathname
- Pages must handle loading states (API calls), error states (toast.error), and empty states (friendly messages)
- When adding new tenant-scoped pages, add the route under `t/[tenantId]/` and add nav item in `(app)/layout.tsx` `navItems` array

### Testing Requirements

- Test that unauthenticated users are redirected to `/login`
- Test sidebar navigation links are correctly built with tenant ID
- Test each page handles API errors gracefully with toast notifications
- Test finance hub tabs (Expenses, Payments, Transfers, Audit Log) render correctly
- Test debt registry with summary cards, status filtering, and QR settle flow
- Test cash out creation flow with all three split types (equal, custom, percentage)
- Test notification center read/unread status updates
- Test member creation works for both linked and ghost members

### Common Patterns

- **Page data fetching**: `useEffect` on mount calls API, stores result in `useState`, handles loading/error
- **Tenant ID from URL**: `const { tenantId } = useParams()` in pages, regex in layout
- **Navigation active state**: `isActive(href)` compares `pathname === href` for sidebar highlight
- **Toast feedback**: `toast.success('...')` on success, `toast.error('...')` on failure (from sonner)
- **Form submission**: `e.preventDefault()`, set loading state, try/catch API call, toast, router.push on success

## Dependencies

### Internal

- `../../lib/auth.tsx` — `useAuth()` for authentication state and guard
- `../../lib/api.ts` — All domain API objects (`tenantApi`, `memberApi`, `cashOutApi`, `noteApi`, `transferApi`, `recurringApi`, `reportApi`, `activityApi`, `notificationApi`, `bankConfigApi`, `ghostApi`, `bankListApi`, `aiSettingsApi`, `telegramApi`)
- `../../lib/types.ts` — All response/request types
- `../../components/` — `AppSidebar`, `CashOutForm`, `BalanceBadge`, `DebtGraph`, `MemberSelector`, `CopilotSidePanel`, `DynamicIslandCopilot`, `NotificationPopover`, `QuickActionOverlay`, `LineItemsForm`, `MemberForm`, `RecurringCashOutForm`, `SimpleTransferQrModal`
- `../../components/ui/` — shadcn/ui primitives (Button, Card, Dialog, Input, Label, Select, Separator, Table, Tabs, Textarea, Badge, DropdownMenu, PaginationControls)
- `../../lib/hooks/` — `usePaginatedData` for paginated list pages

### External

| Package           | Purpose                                       |
| ----------------- | --------------------------------------------- |
| `next/navigation` | `useRouter()`, `usePathname()`, `useParams()` |
| `sonner`          | Toast notifications                           |
| `gsap`            | Page entrance animations                      |
| `recharts`        | Charts in reports page                        |
| `lucide-react`    | Navigation and action icons                   |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
