<!-- Parent: ../AGENTS.md -->
<!-- Generated: 2026-04-13 | Updated: 2026-04-29 -->

# UI (shadcn/ui Primitives)

## Purpose
Auto-generated shadcn/ui component primitives, packaged as the frontend design system under `lib/ui/`. These are the base building blocks for all UI in the application. They are managed by the shadcn CLI and should not be manually edited unless absolutely necessary — use `npx shadcn@latest add <component>` to add new primitives.

## Key Files
| File | Description |
|------|-------------|
| `index.ts` | Package barrel — explicit named re-exports of every public primitive and prop type (no `export *`) |
| `<primitive>/` | One directory per primitive (see below). Each holds the component and an `index.ts` barrel, so `@/lib/ui/<primitive>` resolves to a single, cohesive module |

### Primitives
| Primitive | Description |
|-----------|-------------|
| `badge/` | Status indicator — variants: `default`, `secondary`, `destructive`, `outline`. Used for payment status, balance display |
| `button/` | Button — variants: `default`, `destructive`, `outline`, `secondary`, `ghost`, `link`. Sizes: `default`, `sm`, `lg`, `icon`. Used everywhere for actions |
| `card/` | Container — `Card`, `CardHeader`, `CardTitle`, `CardDescription`, `CardContent`, `CardFooter`. Used for page sections, tenant cards, debt cards |
| `dialog/` | Modal dialog — `Dialog`, `DialogTrigger`, `DialogContent`, `DialogHeader`, `DialogTitle`, `DialogDescription`, `DialogFooter`. Used for confirmations and forms |
| `dropdown-menu/` | Dropdown menu — built on `@radix-ui/react-dropdown-menu`. Used for user menu, mobile navigation |
| `input/` | Text input — styled form input. Used in forms throughout the app |
| `label/` | Form label — accessible label element. Used alongside Input/Select |
| `pagination-controls/` | Pagination UI with page size selector and navigation buttons — used by list pages for paginated data display |
| `select/` | Select dropdown — built on `@radix-ui/react-select`. Used in `MemberSelector` and forms |
| `separator/` | Horizontal/vertical divider — built on `@radix-ui/react-separator`. Used in sidebar layout |
| `table/` | Data table — `Table`, `TableHeader`, `TableBody`, `TableRow`, `TableHead`, `TableCell`. Used in `PaymentTable` |
| `tabs/` | Tab navigation — built on `@radix-ui/react-tabs`. Used in `SplitForm` for equal/custom/percentage tabs |
| `textarea/` | Multi-line text input — used for notes and descriptions |

## Subdirectories
| Directory | Purpose |
|-----------|---------|
| `__tests__/` | Unit tests for the primitives (button, badge, card, empty-state, OTP/PIN inputs, QR modal, side panel, member action dialog) |
| `<primitive>/` | One directory per primitive: the component plus an `index.ts` barrel |

## For AI Agents

### Working In This Directory
- **Do not manually edit** these files unless fixing a bug in the shadcn component itself
- To add new components: `npx shadcn@latest add <component-name>` from the `frontend/` directory
- To regenerate/update existing components: `npx shadcn@latest add <component-name>` (overwrites)
- Configuration is in `../../../components.json` — style `base-nova`, icons from `lucide-react`
- All components use the `cn()` utility from `@/lib/helpers/utils` for className merging
- Components use CSS custom properties for theming (defined in `../../app/globals.css`)

### Testing Requirements
- These components are tested by shadcn/ui upstream — focus tests on how they are used in domain components
- If you modify a component, test all its variants (e.g., all button variants, badge variants)

### Common Patterns
- **Import pattern**: `import { Button } from '@/lib/ui/button'` — always use the `@/` alias
- **Variant pattern**: Components use `class-variance-authority` (CVA) for variant definitions
- **Composition pattern**: Complex components (Card, Table, Dialog) export multiple sub-components
- **Radix primitives**: Some components wrap Radix UI primitives (Select, DropdownMenu, Tabs, Separator, Dialog)

## Dependencies

### Internal
- `../helpers/utils.ts` — `cn()` utility for className merging (required by all components)

### External
| Package | Purpose |
|---------|---------|
| `@radix-ui/react-dropdown-menu` | DropdownMenu primitive |
| `@radix-ui/react-select` | Select primitive |
| `@radix-ui/react-separator` | Separator primitive |
| `@radix-ui/react-tabs` | Tabs primitive |
| `class-variance-authority` | Component variant definitions |
| `clsx` + `tailwind-merge` | Via `cn()` utility |
| `lucide-react` | Icons used in some components |

<!-- MANUAL: Any manually added notes below this line are preserved on regeneration -->
