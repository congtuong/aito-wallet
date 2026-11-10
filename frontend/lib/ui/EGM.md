# UI (Design-System Package)

## Overview

The frontend design-system package. `index.ts` is the barrel that exposes every public primitive under a single `@/lib/ui/*` import path, while the child directories hold the primitives that are physically co-located here rather than owned by a feature package.

Most primitives (button, card, dialog, table, tabs, …) were relocated to their owning feature under `components/<feature>/ui/` and are re-exported from this barrel; the barrel is the stable surface. The three directories that remain here — `otp-input/`, `scroll-area/`, `member-initial-avatar/` — are cross-feature primitives with no single owning feature.

`resolve-token-color.ts` is the exception to the barrel rule: it is a standalone module that is deliberately **not** re-exported from `index.ts`, because it is a canvas/SVG colour utility rather than a rendered primitive.

## Interface

Barrel (`index.ts`) — every public name of the package:

- `Badge`, `badgeVariants`, type `BadgeProps`
- `Button`, `buttonVariants`
- `Card`, `CardContent`, `CardDescription`, `CardFooter`, `CardHeader`, `CardTitle`, `cardVariants`, type `CardProps`
- `Dialog`, `DialogContent`, `DialogDescription`, `DialogFooter`, `DialogHeader`, `DialogTitle`, `DialogTrigger`
- `DropdownMenu`, `DropdownMenuCheckboxItem`, `DropdownMenuContent`, `DropdownMenuGroup`, `DropdownMenuItem`, `DropdownMenuLabel`, `DropdownMenuPortal`, `DropdownMenuRadioGroup`, `DropdownMenuRadioItem`, `DropdownMenuSeparator`, `DropdownMenuShortcut`, `DropdownMenuSub`, `DropdownMenuSubContent`, `DropdownMenuSubTrigger`, `DropdownMenuTrigger`
- `EmptyState`
- `Input`, type `InputProps`
- `Label`
- `MemberActionDialog`
- `MemberInitialAvatar`, type `MemberInitialAvatarProps`, type `MemberInitialAvatarSize`
- `OtpInput`, type `OtpInputProps`
- `PaginationControls`
- `PinInput`, type `PinInputProps`
- `QrModal`, type `QrModalProps`
- `ScrollArea`, `ScrollBar`
- `Select`, `SelectContent`, `SelectGroup`, `SelectItem`, `SelectLabel`, `SelectScrollDownButton`, `SelectScrollUpButton`, `SelectSeparator`, `SelectTrigger`, `SelectValue`
- `Separator`
- `Sheet`, `SheetClose`, `SheetContent`, `SheetDescription`, `SheetFooter`, `SheetHeader`, `SheetTitle`, `SheetTrigger`
- `SidePanel`, `SidePanelDescription`, `SidePanelHeader`, `SidePanelTitle`
- `Table`, `TableBody`, `TableCaption`, `TableCell`, `TableFooter`, `TableHead`, `TableHeader`, `TableRow`
- `Tabs`, `TabsContent`, `TabsList`, `TabsTrigger`
- `Textarea`, type `TextareaProps`

Standalone module (`resolve-token-color.ts`):

- `resolveTokenColor(token: string): string | null` — resolves a CSS custom property to a concrete `#rrggbb` string.
- `resolveTokenColors(tokens: string[]): string[]` — resolves a list of tokens, dropping the ones that cannot be resolved.
- `resolveHighContrastPair(darkToken: string, lightToken: string): { dark: string; light: string } | null` — resolves a pair and orders it dark-first by WCAG relative luminance.

Subdirectories:

- [otp-input](./otp-input/EGM.md) — the OTP / PIN entry row of single-cell inputs.
- [scroll-area](./scroll-area/EGM.md) — the base-UI scroll container with a styled scrollbar.
- [member-initial-avatar](./member-initial-avatar/EGM.md) — the initial-circle member avatar.

## Invariants

- The barrel uses explicit named re-exports, never `export *` — a new export must be added by hand, and an unlisted primitive is not part of the public surface.
- Primitives owned by a feature package (under `components/<feature>/ui/`) are re-exported here unchanged; their implementation stays with the feature, this package only guarantees the import path.
- The three in-package primitives are duplicated by an `index.ts` of their own so that `@/lib/ui/<primitive>` resolves to a single cohesive module.
- `resolve-token-color.ts` is intentionally excluded from the barrel — it is a colour-resolution utility, not a rendered primitive.
- `resolveTokenColor` returns `null` (never throws) when there is no DOM, the token is unknown, or the colour space is unsupported; every caller must have a fallback.
- `resolveTokenColors` drops unresolvable tokens rather than failing the whole list — the returned array may be shorter than the input.
- `resolveHighContrastPair` always returns the darker colour as `dark` and the lighter as `light`, regardless of the argument order, so the pair stays readable in either theme.
- Colour conversion supports `#rgb` / `#rgba` / `#rrggbb` / `#rrggbbaa`, `rgb()` / `rgba()`, and `oklch()`. Anything else resolves to `null`.
- The design tokens in `globals.css` are `oklch(...)`, so the conversion is arithmetic (OKLCH → OKLab → linear sRGB → sRGB) rather than canvas-based — a canvas is unavailable in some rendering environments.
- Primitives use the `cn()` utility from `@/components/parts/helpers/utils` for className merging; they do not hand-roll `clsx` + `tailwind-merge` calls.
- Primitives are themed exclusively through CSS custom properties, so a theme switch never requires re-rendering a primitive.

## Side Effects

- `resolveTokenColor` reads the computed style of `document.documentElement` — this is a style read that can force a style recalculation, and it is meaningless during server rendering (it returns `null` there).
- The primitives themselves are pure renders plus the DOM the underlying Radix / base-UI libraries mount; they perform no network calls and no storage access.
- Interactive primitives (Dialog, DropdownMenu, Select, Sheet, Tabs) delegate focus trapping, portals, and keyboard handling to Radix / base-UI; this package adds no behaviour of its own on top.

## Verification

- Run: `cd frontend && bun test`
