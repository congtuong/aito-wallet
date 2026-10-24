<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-05-18 -->

# Components

## Purpose
Reusable frontend components for CourtPay: navigation, forms, quick actions, ghost-member upgrades, transaction/settlement QR experiences, copilot/chat UI, dashboard summaries, landing screens, and notifications. The shadcn/base UI primitives live in the `lib/ui/` design-system package.

## Key Files
| File | Description |
|------|-------------|
| `AppProviders.tsx` | Root provider composition used by the app layout |
| `AppSidebar.tsx` | Main desktop sidebar with tenant switcher, navigation, and account actions |
| `CashOutForm.tsx` | Core expense create/edit form with split logic and line-item management |
| `QuickActionOverlay.tsx` | Central quick-action surface for high-frequency flows |
| `NotificationPopover.tsx` | Cross-app notification entry point |
| `CopilotChat.tsx` | Main CopilotKit chat surface |
| `CopilotSidePanel.tsx` | Tenant-aware copilot side panel |
| `DynamicIslandCopilot.tsx` | Floating copilot trigger/input |
| `PreferenceDock.tsx` | Compact locale/theme control used in auth layouts |
| `MemberForm.tsx` | Member create/edit form |
| `RecurringCashOutForm.tsx` | Recurring expense form |
| `DebtGraph.tsx` | Debt visualization component |
| `Mermaid.tsx` | Mermaid diagram renderer for guide/visual explanations |

## Subdirectories
Each feature folder owns the whole slice of that domain — its components plus its
`api/`, `types/`, `ui/`, `helpers/`, `hooks/` and `context/`. A module goes in the
feature that uses it, not in `lib/`.

| Directory | Purpose |
|-----------|---------|
| `activity/` | Activity feed components and its API client |
| `auth/` | Login/register UI and its context |
| `bank-configs/` | Bank configuration controls such as `BankSelector` and its types |
| `cash-out/` | Expense create/edit flow — forms, validation, panels, tenant-member helpers, and the shared auth context |
| `copilot/` | Copilot tool renderers for structured AI results |
| `dashboard/` | Dashboard-specific summary/presentation components and its types |
| `events/` | Event calendar views, its API client, hooks, types, and UI |
| `finance/` | Finance hub views, its API client, helpers, hooks, types, and UI |
| `forms/` | Cross-feature form helpers and the shared line-item sub-components |
| `landing/` | Guest landing page views |
| `layouts/` | App shell and layout components |
| `members/` | Member management views, its API client, helpers, types, and the locale context |
| `motion/` | Motion utilities and the reduced-motion hook |
| `notifications/` | Notification action renderers, action handlers, and its API client |
| `onboarding/` | Telegram-link onboarding steps |
| `parts/` | Sub-components of a large component, plus the quick-action surface and its context |
| `settings/` | Settings views, its API client, helpers, and types |
| `share/` | Public share-portal views and its hooks |
| `transactions/` | Transaction, QR, settlement, and history components |

## For AI Agents

### Working In This Directory
- Most domain components are Client Components and depend on hooks, browser APIs, GSAP, or app contexts
- Prefer composing existing primitives/components over creating parallel UI patterns
- Forms generally rely on typed props + parent-owned API submission logic
- Payment and settlement UI often depends on QR generation and VND formatting helpers from `lib/api/`
- Copilot and notification components are specialized integration points; keep their contracts narrow

### Testing Requirements
- Test form components across loading/validation/success/error states
- Test navigation/overlay components for visibility and routing behavior
- Test QR/transaction components for correct data rendering and empty states
- Test notification action renderers/handlers with mocked action APIs
- Test `QuickSignUpCard` expand/collapse, pre-fill, validation, and redirect flow
- Test dashboard and landing presentation components with realistic props

### Common Patterns
- **Named props interfaces** for public component APIs
- **VND formatting via helpers** rather than inline formatting
- **GSAP-enhanced presentation** for dashboard, guide, landing, and ghost portal flows
- **shadcn/base UI composition** for consistent buttons, cards, dialogs, labels, and inputs
- **Context-driven overlays/panels** for quick actions and copilot experiences

## Dependencies

### Internal
- `../lib/api/` — domain APIs and formatting helpers (one module per domain; `api/index.ts` is the compatibility barrel)
- `../lib/types/` — shared request/response and domain types (one module per domain; `types/index.ts` is the compatibility barrel)
- `../lib/context/*-context.tsx` — auth, locale, theme, quick action, copilot session state
- `../lib/ui/` — design-system primitives used throughout component implementations

### External
- `gsap` — motion/animation
- `lucide-react` — icons
- `@copilotkit/react-core` + `@copilotkit/react-ui` — copilot surfaces
- `mermaid` and `qrcode` via consuming components/pages where needed

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
