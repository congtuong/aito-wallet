<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# Components

## Purpose
React components for the CourtPay frontend. Contains domain-specific business components for expense splitting, payment display, debt visualization, member selection, bank config management, AI copilot interface, notification UI, and transaction forms, as well as subdirectories for shadcn/ui primitives, transaction components, bank config UI, and copilot tool renderers.

## Key Files
| File | Description |
|------|-------------|
| `AppSidebar.tsx` | Sidebar navigation with tenant switcher — displays current tenant, navigation links (Dashboard, Finance, Community, Settings), user menu with logout |
| `BalanceBadge.tsx` | Displays member balance with color-coded styling: green for positive (credit), red for negative (debt), gray for zero. Uses `formatVnd()` for VND formatting |
| `CashOutForm.tsx` | Expense creation/editing form with line items and split management — supports creating and editing cash outs with per-item splits, split type selection (equal, custom, percentage) |
| `CopilotChat.tsx` | AI chat interface via CopilotKit — conversational UI for expense management, queries, and assistant interactions |
| `CopilotKitBoundary.tsx` | CopilotKit provider wrapper — wraps child components with CopilotKit context |
| `CopilotKitWithAuth.tsx` | Auth-aware CopilotKit provider — injects JWT auth token into CopilotKit configuration |
| `CopilotSidePanel.tsx` | Side panel for AI copilot — slide-out panel containing the copilot chat interface |
| `DebtGraph.tsx` | Visual debt relationship cards rendered in a responsive grid. Accepts `DebtEntry[]` and shows from/to member names with amount. Uses GSAP stagger animation on mount |
| `DynamicIslandCopilot.tsx` | Floating copilot trigger button — dynamic island-style button that opens the copilot side panel |
| `LineItemsForm.tsx` | Line item entry for expenses with per-item splits — manages multiple expense line items each with their own split configuration |
| `MemberForm.tsx` | Member create/edit form — form for creating new members and editing existing member details |
| `MemberSelector.tsx` | Single-select member picker that fetches members from `memberApi.list(tenantId)` and renders a shadcn `Select` dropdown. Shows loading state while fetching |
| `NotificationPopover.tsx` | Notification bell with popover showing unread notifications — displays notification count badge, popover list with read/unread status |
| `QuickActionOverlay.tsx` | Quick action overlay for common operations — provides quick access to frequent actions like creating expenses, transfers |
| `RecurringCashOutForm.tsx` | Recurring expense form with cron pattern — create/edit recurring expenses with cron schedule, amount, and split configuration |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `ui/` | shadcn/ui primitive components — auto-generated, do not manually edit (see `ui/AGENTS.md`) |
| `transactions/` | Transaction forms and QR modals — `TransactionForm`, `TransactionHistoryTable`, `BankTransferQrCard`, `SimpleTransferQrModal` |
| `bank-configs/` | Bank configuration UI — `BankSelector`, `BankConfigForm`, `BankConfigCard` |
| `copilot/` | AI copilot tool renderers — `BaseToolRenderer`, `ReportRenderer`, `ListExpensesRenderer`, `CreateExpenseRenderer`, `BankTransferQrRenderer` |

## For AI Agents

### Working In This Directory
- All domain components are Client Components (`'use client'`) because they use React hooks or browser APIs
- Components import types from `@/lib/types` and API functions from `@/lib/api`
- Use shadcn/ui primitives from `@/components/ui/` for consistent styling
- When creating new domain components, follow the pattern: named interface for props, `'use client'` directive if hooks are needed, import `formatVnd` for monetary display
- `CashOutForm` is the most complex form — it manages line items with per-item splits and split type selection (equal, custom, percentage)
- `AppSidebar` handles navigation state and tenant switching — changes to nav items must be reflected here
- Copilot components (`CopilotChat`, `CopilotSidePanel`, `DynamicIslandCopilot`) integrate with CopilotKit for AI assistant functionality

### Testing Requirements
- Test `BalanceBadge` with positive, negative, and zero balances
- Test `CashOutForm` validation: line items, split calculations (equal, custom, percentage)
- Test `MemberSelector` loading, loaded, and error states
- Test `MemberForm` for both create and edit modes
- Test `DebtGraph` with empty debts array and with debt entries
- Test `NotificationPopover` with unread notifications and empty state
- Test `AppSidebar` navigation links and tenant switcher
- Test `RecurringCashOutForm` with cron pattern validation
- Test transaction components in `transactions/` subdirectory

### Common Patterns
- **Props interface**: Named interface at top of file, e.g., `interface BalanceBadgeProps { balance: number }`
- **VND formatting**: Always use `formatVnd()` from `@/lib/api` — never format currencies manually
- **Color-coded status**: Map status strings to shadcn Badge variants (`'default'`, `'destructive'`, `'secondary'`, `'outline'`)
- **GSAP animation**: Use `useEffect` with `gsap.timeline()` for staggered card animations; reference elements via `ref` callback pattern
- **API data loading**: `useEffect` on mount to fetch data, `useState` for loading/data/error states, `.catch()` for error handling

## Dependencies

### Internal
- `../lib/api.ts` — `formatVnd`, `memberApi`, and domain API functions
- `../lib/types.ts` — `DebtEntry`, `MemberResponse`, `PaymentResponse`, `SplitType`, `CashOutLineItemCreate`, `CashOutLineItemResponse` types
- `../lib/quick-action-context.tsx` — Quick action overlay context
- `../lib/copilot-actions.tsx` — CopilotKit action definitions
- `../lib/copilot-panel.ts` — Copilot side panel state management
- `../components/ui/` — shadcn/ui primitives (Badge, Button, Card, Input, Label, Select, Table, Tabs, PaginationControls)

### External
- `gsap` — Animation library (used in DebtGraph)
- `lucide-react` — Icons (ArrowRight in DebtGraph, navigation icons)
- `@copilotkit/react-core` — CopilotKit React integration
- `@copilotkit/react-ui` — CopilotKit UI components

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
