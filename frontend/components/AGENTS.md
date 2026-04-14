<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-13 -->

# Components

## Purpose
React components for the CourtPay frontend. Contains domain-specific business components for expense splitting, payment display, debt visualization, and member selection, as well as a `ui/` subdirectory of shadcn/ui primitive components.

## Key Files
| File | Description |
|------|-------------|
| `BalanceBadge.tsx` | Displays member balance with color-coded styling: green for positive (credit), red for negative (debt), gray for zero. Uses `formatVnd()` for VND formatting |
| `DebtGraph.tsx` | Visual debt relationship cards rendered in a responsive grid. Accepts `DebtEntry[]` and shows from/to member names with amount. Uses GSAP stagger animation on mount |
| `MemberSelector.tsx` | Single-select member picker that fetches members from `memberApi.list(tenantId)` and renders a shadcn `Select` dropdown. Shows loading state while fetching |
| `PaymentTable.tsx` | Payment history table with columns for member, amount, source, status (color-coded Badge), date. Optional `onVerify` callback adds verify/reject action buttons for pending payments |
| `SplitForm.tsx` | Multi-tab expense split form with three modes: Equal (divide by participant count), Custom (per-member VND amounts), Percentage (per-member % with 100% validation). Manages participant selection checkboxes and split calculations |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `ui/` | shadcn/ui primitive components — auto-generated, do not manually edit (see `ui/AGENTS.md`) |

## For AI Agents

### Working In This Directory
- All domain components are Client Components (`'use client'`) because they use React hooks or browser APIs
- Components import types from `@/lib/types` and API functions from `@/lib/api`
- Use shadcn/ui primitives from `@/components/ui/` for consistent styling
- When creating new domain components, follow the pattern: named interface for props, `'use client'` directive if hooks are needed, import `formatVnd` for monetary display
- `SplitForm` is the most complex component — it manages three split modes with validation (custom sum must equal total, percentages must sum to 100%)

### Testing Requirements
- Test `BalanceBadge` with positive, negative, and zero balances
- Test `SplitForm` validation: equal split calculation, custom amount sum matching total, percentage sum equaling 100%
- Test `MemberSelector` loading, loaded, and error states
- Test `PaymentTable` with empty data and with payments including verify actions
- Test `DebtGraph` with empty debts array and with debt entries

### Common Patterns
- **Props interface**: Named interface at top of file, e.g., `interface BalanceBadgeProps { balance: number }`
- **VND formatting**: Always use `formatVnd()` from `@/lib/api` — never format currencies manually
- **Color-coded status**: Map status strings to shadcn Badge variants (`'default'`, `'destructive'`, `'secondary'`, `'outline'`)
- **GSAP animation**: Use `useEffect` with `gsap.timeline()` for staggered card animations; reference elements via `ref` callback pattern
- **API data loading**: `useEffect` on mount to fetch data, `useState` for loading/data/error states, `.catch()` for error handling

## Dependencies

### Internal
- `../lib/api.ts` — `formatVnd`, `memberApi`, and domain API functions
- `../lib/types.ts` — `DebtEntry`, `MemberResponse`, `PaymentResponse`, `SplitType` types
- `../components/ui/` — shadcn/ui primitives (Badge, Button, Card, Input, Label, Select, Table, Tabs)

### External
- `gsap` — Animation library (used in DebtGraph)
- `lucide-react` — Icons (ArrowRight in DebtGraph)

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
