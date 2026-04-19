<!-- Parent: ../../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-13 -->

# (app) Route Group — Authenticated Pages

## Purpose

Route group for all authenticated pages. The `layout.tsx` provides a sidebar navigation layout with auth guard (redirects to `/login` if not authenticated), and the nested pages handle tenant-scoped operations: dashboard, members, cash outs, transfers, recurring expenses, reports, activity history, settings, and profile.

## Key Files

| File               | Description                                                                                                                                                                                                                                                         |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `layout.tsx`       | Authenticated layout — desktop sidebar (256px, hidden on mobile) with nav items, mobile hamburger dropdown menu, user info dropdown with logout. Extracts `tenantId` from pathname via regex to build navigation links. Redirects unauthenticated users to `/login` |
| `join/page.tsx`    | Join group page — form to enter an invite code and join an existing tenant via `tenantApi.join()`                                                                                                                                                                   |
| `profile/page.tsx` | User profile page — displays user info (name, email, phone) from `useAuth()`                                                                                                                                                                                        |

## Subdirectories

| Directory       | Purpose                                                                                        |
| --------------- | ---------------------------------------------------------------------------------------------- |
| `t/[tenantId]/` | Tenant-scoped pages — all routes below `t/:tenantId/` operate within a specific tenant context |

### Tenant-Scoped Pages (`t/[tenantId]/`)

| File                      | Description                                                                       |
| ------------------------- | --------------------------------------------------------------------------------- |
| `page.tsx`                | Tenant dashboard — overview of the selected tenant                                |
| `cash-outs/page.tsx`      | Cash out list — displays all cash outs for the tenant                             |
| `cash-outs/new/page.tsx`  | Create cash out — form with `SplitForm`, `MemberSelector` for new expense         |
| `cash-outs/[id]/page.tsx` | Cash out detail — view single cash out with notes, status actions (close/cancel)  |
| `history/page.tsx`        | Activity history — full audit trail via `activityApi.list()`                      |
| `members/page.tsx`        | Member list — all members with balances using `BalanceBadge`                      |
| `members/new/page.tsx`    | Add member — form to create new member (can be ghost member without user account) |
| `recurring/page.tsx`      | Recurring expense management — list, create, toggle active/inactive               |
| `reports/page.tsx`        | Reports — summary charts, monthly breakdown (Recharts), debt graph, CSV export    |
| `settings/page.tsx`       | Group settings — tenant name, invite code display, leave/delete group             |
| `transfers/page.tsx`      | Transfers — list peer-to-peer transfers and create new transfer                   |

## For AI Agents

### Working In This Directory

- All pages are Client Components (`'use client'`) — they use `useAuth()`, `useRouter()`, or React hooks
- `tenantId` is extracted from the URL via `useParams()` or from pathname regex in layout
- The layout provides sidebar navigation with 8 items: Dashboard, Members, Cash Outs, Transfers, Recurring, History, Reports, Settings
- Navigation items are dynamically built using the current `tenantId` extracted from pathname
- Pages must handle loading states (API calls), error states (toast.error), and empty states (friendly messages)
- When adding new tenant-scoped pages, add the route under `t/[tenantId]/` and add nav item in `(app)/layout.tsx` `navItems` array

### Testing Requirements

- Test that unauthenticated users are redirected to `/login`
- Test sidebar navigation links are correctly built with tenant ID
- Test each page handles API errors gracefully with toast notifications
- Test cash out creation flow with all three split types (equal, custom, percentage)
- Test transfer creation validates from/to member are different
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
- `../../lib/api.ts` — All domain API objects (`tenantApi`, `memberApi`, `cashOutApi`, `noteApi`, `transferApi`, `recurringApi`, `reportApi`, `activityApi`)
- `../../lib/types.ts` — All response/request types
- `../../components/` — `BalanceBadge`, `DebtGraph`, `MemberSelector`, `PaymentTable`, `SplitForm`
- `../../components/ui/` — shadcn/ui primitives (Button, Card, Dialog, Input, Label, Select, Separator, Table, Tabs, Textarea, Badge, DropdownMenu)

### External

| Package           | Purpose                                       |
| ----------------- | --------------------------------------------- |
| `next/navigation` | `useRouter()`, `usePathname()`, `useParams()` |
| `sonner`          | Toast notifications                           |
| `gsap`            | Page entrance animations                      |
| `recharts`        | Charts in reports page                        |
| `lucide-react`    | Navigation and action icons                   |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
