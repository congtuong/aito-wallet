---
title: "Phone layout pass: every list row survives 320–390px"
description: "The compact shell is sound, but list rows, badges and the pager still assume desktop width. Status pills wrap inside a 16px shell, the pager clips at both edges, and two dense rows collapse their member names to a few pixels."
type: fix
priority: P1
effort: 1-2d
status: implemented
created: 2026-11-19
branch: main
tags: [frontend, responsive, mobile, design-system]
---

# Phone layout pass

## Outcome

Every authenticated surface renders correctly at 320, 360 and 390 CSS px in both
locales: no clipped content, no text spilling out of a pill, no row collapsing
its primary label below readability, and no control cut off at the viewport
edge. The fixes follow the layout pattern the codebase already uses
(`SettleDebtPanel`, `EventActionBar`, `EventInvoiceCard`), so the result looks
like the rest of the app rather than a new convention.

## Constraints

- **Layout and Tailwind classes only.** No data, API, auth, or business-logic
  changes; no copy changes beyond what already exists in the dictionaries.
- **Both locales must pass.** Vietnamese labels are the long case
  (`Đã trả một phần`, `Đang chờ duyệt`, `Chuyển thành chi phí`); English is the
  short case. Acceptance runs vi and en.
- **Desktop stays as-is.** Fixes are additive breakpoints (`sm:`, `md:`); the
  ≥768px layout must not change.
- **No new component library or design tokens.** Reuse `Badge`, `Card`,
  `Button`, and the existing responsive patterns.
- **The staff shell is out of bounds.** `AppMobileHeader`, `MobileTabBar`,
  `duo-canvas` and the main scroll container already handle safe-area insets
  and padding correctly.

## Evidence (measured, not assumed)

Measured in a temporary harness that mounted the real components at 360×900 with
`courtpay.locale=vi`, reading `scrollWidth - clientWidth` and
`scrollHeight - clientHeight` per element, plus screenshots. Numbers are the
overflow in CSS px.

| # | Surface | Measured | Root cause |
|---|---|---|---|
| 1 | `Badge` primitive | label pill `37×14`, content `23px` tall → 23px vertical spill at 320/360/390 | `badgeVariants` has no `whitespace-nowrap`; compact call sites pin `h-4`, so a wrapping label grows outside the pill |
| 2 | Transfers list row (`FinanceTabViews.tsx:461-492`) | row `dx=21–38`; name column squeezed to `18px` at 320 | `shrink-0` amount/date column + no wrap; badge and description share one squeezed line |
| 3 | `PaginationControls` | container `dx=68/48/33` at 320/360/390 | up to 7 × 40px page buttons + arrows, no wrap, no compact variant |
| 4 | `SettleBatchList` header + row | header `dx=17` at 320; member names collapse to `4–8px` | title + two filter chips on one `justify-between` line; row is the same squeezed pattern as #2 |
| 5 | `CashOutSettlementsCard` | name row `dx=25`; amount/actions row `dx=37`; badge spill 8–16px @320 | names have no `min-w-0`/`truncate`; badge sits in a `h-4` pill |
| 6 | `RecurringTabItemCard` | bottom action row `dx=4` at 320 | three icon buttons + "next run" text on one line |
| 7 | `HistoryView` table | inner scroller `dx=90` at 320; date wraps to 3 lines | 4-column table squeezed into 288px |
| 8 | `ArchiveMemberTable` | 4 columns, no mobile layout | table rendered directly inside `overflow-y-auto` |
| 9 | `FinanceTabs` pill | — | GSAP pill width depends on `tabs.length`; a locale switch (same length, longer labels) leaves a stale width |

Not defects (re-measured; earlier draft listed them by inference from the fix
maths, not from a render):

- `DebtSummaryTiles` never renders. Its only consumer is `DebtSummaryHeader` →
  `DebtListPanel`, and `members/page.tsx:494` records that the panel was removed
  in Phase 08; `grep` finds no importer of `DebtListPanel`. Dead code, not a
  live-screen bug — do not "fix" it in this pass.
- `SettleMetricStrip` (live, `SettleTab.tsx:290`) re-measured in a page-width
  container: no overflow at 360 or 390 with `123.456.789 ₫`; only 2px at 320
  with a 9-digit amount, because the label wraps and the tile grows in height.
  Below the acceptance floor, and not worth a layout change.

Secondary, static (no measurement needed):

- `NotificationList` title block lacks `min-w-0`; a long title pushes the date.
- `QuickActionOverlayDialog` uses `p-8` on phones → 224px of content at 320.
- `chat/page.tsx` pins `min-h-[720px]` / `h-[660px]`.

Note: `main` is `overflow-visible` on mobile and the page wrapper is
`w-full overflow-x-clip` (`app/(app)/layout.tsx:307-309,341-349`), so horizontal
overflow is clipped silently instead of producing a scrollbar — which is why
these defects read as "cut off" rather than "scrollable".

## Non-goals

- Landing/marketing pages (`components/landing/*`), auth pages and the public
  share portal — separate surfaces, no reported defects.
- Desktop redesign, density changes, or a new spacing scale.
- Replacing `overflow-x-clip` with a visible debug overlay in production.
- Any i18n key additions beyond what already exists.

## Approach

Two layers, in this order.

**A. Primitives** — stop the bleed once for every consumer:

- `badge.tsx`: add `whitespace-nowrap leading-none` to the base.
- Compact badges: replace `h-4` with `min-h-4` at the 8 call sites
  (`FinanceTabViews.tsx:218,351,475`, `SettleBatchList.tsx:137`,
  `RecurringTabItemCard.tsx:67,83`, `EventStatusPill.tsx:28`,
  `CashOutLineItemsCard.tsx`, `CashOutSettlementsCard.tsx:92,152`).
- `BalanceBadge.tsx`: `shrink-0 tabular-nums`.
- `PaginationControls`: compact pager below `sm` — prev / `Page X / Y` / next —
  keeping the numbered row at `sm+`. One change fixes members, finance,
  notifications and activity.

**B. Rows that still squeeze** — apply the existing
`flex-col gap-3 sm:flex-row sm:items-center sm:justify-between` pattern:

- Transfers row → identity/status block, then amount/date block, actions footer.
- Batch row → from/to pair, then badge + amount + button.
- Cash-out settlements row → names with `min-w-0 truncate`, amount on its own
  line, actions below at `sm-`.
- Recurring footer → `flex-wrap`.
- Batch list header → `flex-wrap` so the filter chips drop below the title.

**C. Tables** — `HistoryView` gets the members-list treatment (card list below
`md`, table above). `ArchiveMemberTable` gets an `overflow-x-auto` +
`min-w-[34rem]` wrapper inside the side panel (it is a rare, low-traffic view;
a card list would be more code than it is worth).

**D. Residuals** — `NotificationList` title `min-w-0 truncate`; `FinanceTabs`
recomputes the pill on label change (`tabs` in deps, `ResizeObserver` on the
active button); `QuickActionOverlayDialog` `p-5 md:p-10`; chat page replaced
fixed heights with `calc(100dvh - …)` bounded by `min-h`.

## Acceptance criteria

1. Fixture harness (temporary route mounting the affected components with long
   Vietnamese names and 8-digit amounts) reports **zero** elements with
   `scrollWidth - clientWidth > 1` (excluding `overflow-x: auto` scrollers) and
   `scrollHeight - clientHeight > 1` on labels, at 320, 360, 390 in vi and en.
2. Screenshot check at 360: the transfer status pill contains its label on one
   line; the pager shows no clipped button.
3. `bun run lint` (0 errors) and `bun run build` succeed.
4. `bun test` stays green; any snapshot/classing test that pins the old compact
   badge classes is updated, not deleted.
5. Desktop (1280px) side-by-side screenshot shows no layout change.

## Trade-offs

- **Primitives only** — cheapest, but badges then push rows wider instead of
  shrinking: first failure is the transfers row, where a `shrink-0` amount
  column already leaves the label 18px.
- **Primitives + row restructure (chosen)** — matches `SettleDebtPanel`; first
  failure is a future row added without the pattern, since nothing enforces it.
- **Shared `ListRow` primitive** — consistent by construction, but the six rows
  differ (identity + status, trailing amount stack, footer actions); the slots
  needed now would encode today's five variants and be rewritten on the sixth.
  Cost of switching later is the same six files again.

Better approaches: none — the requested direction (fix the layout in place) is
the right one; the evidence above is all in Tailwind class usage.

## Verification

Harness: temporary `app/dev-resp/page.tsx` with mock props for `TransfersView`,
`PaymentsView`, `HistoryView`, `SettleBatchList`, `CashOutSettlementsCard`,
`RecurringTabItemCard`,
`PaginationControls`, `NotificationList`, `MembersListView` (wrap in
`MemberPinDialogProvider` — it throws without it); Playwright
(Chromium headless already cached) at 320/360/390 with
`localStorage.setItem('courtpay.locale','vi'|'en')`, asserting the overflow
predicate above. Delete the route and the script after the pass; the assertions
are throwaway proof, not a suite.

## Unresolved

- Whether 320px is a supported floor for the product or only a nice-to-have. The
  plan targets it because the fixes are cheap and 360 phones clip at the same
  rows today.

## Delivered (2026-11-19)

16 files, layout classes only.

| Layer | Change |
|---|---|
| `badge.tsx` | base gains `whitespace-nowrap leading-none`; 9 compact call sites move `h-4` → `min-h-4` |
| `BalanceBadge` | `shrink-0 tabular-nums` |
| `PaginationControls` | one arrow pair shared by both layouts; numbered track at `sm+`, `X / Y` below |
| `FinanceTabViews` | transfers row stacks at `sm-` with a `min-w-0` badge/description line; activity history gets a card list below `md` |
| `SettleBatchList` | header wraps; row stacks and the from/to pair stacks on phones |
| `CashOutSettlementsCard` | names truncate inside `min-w-0`; amount and actions stack |
| `RecurringTabItemCard` | footer wraps |
| `ArchiveMemberTable` | `overflow-x-auto` + `min-w-[34rem]` |
| `NotificationList` | title `min-w-0 truncate` |
| `FinanceTabs` | pill re-places on label change (`tabs` dep) and on resize (optional `ResizeObserver`) |
| `QuickActionOverlayDialog` | `p-5 md:p-10` |
| chat page | `100dvh`-bounded heights, `xl` keeps the old 720/660/600 |
| QR placeholders (`qr-modal`, `SettlementQrStates`) | 300px square → `aspect-square w-full max-w-[300px]` (found during verification; 320-only clip) |

Verification: harness re-measured `vi` + `en` at 320/360/390 — **0 unexpected
overflows** (only `truncate`-clipped elements report `scrollWidth >
clientWidth`, as intended). `bun test` 605 pass, `bun run lint` 0 errors (68
pre-existing warnings), `bun run build` succeeds. Harness, Playwright script and
the `next dev`-generated `AGENTS.md` churn were removed.

Implementation notes:

- The first pager attempt rendered two arrow pairs (`sm:hidden` + `hidden
  sm:flex`); jsdom ignores `display:none`, so existing tests saw duplicate
  "Next page" buttons. Restructured to one shared pair instead of loosening the
  tests.
- `ResizeObserver` is guarded — jsdom has neither the API nor layout, and
  `FinancePage.test.tsx` crashed on it.

### Correction: chat page (same day)

The first chat fix was wrong. `h-[calc(100dvh-20rem)] min-h-[360px]` gave the
whole Copilot column 360px, while `CopilotChat` (page variant) stacks a header
banner **plus three suggestion cards** above the `min-h-0 flex-1` conversation.
Measured at 375×667: conversation `2px` tall, `clientHeight 0`, textarea at
`top 672` — outside a 667px viewport. The composer was unreachable, and this
predates the layout pass (the old fixed `660px` hit the same wall).

Second attempt, verified at 375×667 / 360×640 / 768×900 / 1280×900:

- `CopilotChat` page root: `flex flex-col gap-6 md:h-full` (phones size to
  content, `md+` keeps the fixed card).
- Conversation: `h-[55dvh] min-h-[320px] … md:h-auto md:min-h-0 md:flex-1`.
- Suggestions: `order-last … md:order-none`, and `sm:grid-cols-3` (was
  `xl:grid-cols-3`, so they stacked at md too).
- Chat page wrapper: `h-auto md:h-[640px] xl:h-[660px]`.

| Viewport | Conversation height | Composer |
|---|---|---|
| 375×667 | 367px | visible at 423 |
| 360×640 | 352px | visible at 408 |
| 768×900 | 310px | visible at 564 |
| 1280×900 | 350px | visible at 564 |

Full suite re-run after the correction: 605 pass, lint 0 errors, build passes.

### Badge follow-up: the day panel fits, the probe was wrong

`whitespace-nowrap` makes a badge's min-content width its full label, so a flex
parent can no longer squeeze it — the pill keeps its width and overflows the
parent instead of wrapping inside itself. I first "fixed" that by hiding the
status pill in `DayPanelEventBlock` below `md`, using a 46px probe. That probe
was a replica of a **month** cell (`EventsCalendar`, `grid-cols-7`), not the
block's real parent: `DayPanelGrid.tsx:64-68` places blocks absolutely with
`left = LABEL_COL_PX + 4` and `right: 6` inside the full-width phone sheet.

Mounted the real `DayPanelGrid` at phone widths — the pill has room, nothing is
clipped, so the hide was reverted:

| Viewport | Block | Pill | Title | Fits |
|---|---|---|---|---|
| 320 | 212px | 104px (`Đã đóng bình chọn`) | 81px | yes |
| 360 | 252px | 104px | 121px | yes |
| 390 | 282px | 104px | 151px | yes |

Pill's own box reports `dx=0 dy=0` at all three. Every badge surface measured:
`Đã trả một phần` 92×17 in an 88px column, `Đã đóng bình chọn` 104×17,
BalanceBadge `12.345.678 ₫` 98×18, 22-char participant badge 147×21.

Lesson: the probe must mount the real parent. A hand-built container proves the
CSS rule, not the screen.
