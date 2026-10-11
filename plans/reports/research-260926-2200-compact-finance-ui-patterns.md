# Research — Compact & Friendly UI for CourtPay

**Date:** 2026-09-26
**Branch:** `tuongbck/feat/harness-app`
**Trigger:** UI must be more compact and friendly. Show how other platforms do it.

---

## Outcome

A concrete pattern bank + 3 layout mockups for CourtPay's tenant app shell, dashboard, and finance screens, drawn from 5 reference apps (PlaayUp, Tricount, Splitwise, Splid, Moneyminder). Each pattern names its source app and the screen CourtPay should adopt it on. Final mockups are drop-in candidates for the surgical patch in `plans/reports/brainstorm-260926-2156-codebase-simplify.md`.

---

## Direct competitors & references

| App | Domain | Why relevant |
|---|---|---|
| **PlaayUp** (`plaayup.com`) | Badminton group + shuttle fund | Direct competitor. Same domain (badminton sessions, dues, UPI settle). India-only. |
| **Tricount** (`tricount.com`) | Group expense split | Market leader. Tab nav, emoji-grouped tricounts, bunq QR settlement. |
| **Splitwise** (`splitwise.com`) | Group + roommate expense | Most popular. Friend graph + group + balance. Heavy on social features. |
| **Splid 4.0** (2025 redesign) | Group expense | Recent (Jan 2025) redesign with cleaner transaction lists. |
| **Moneyminder** (`moneyminder.com`) | Sports team treasurer | Registration + dues + concessions. Web-first, dense tables. |

**Badminton-specific reference:** PlaayUp only. No other badminton-focused expense app found. Closest analogs are sports-team treasurers (Moneyminder, Clupik, esoftplanner Team Budget).

---

## Pattern 1 — Hero balance card + quick-action row (universal finance)

**Used by:** Splitwise, Tricount, PlaayUp, modern banking apps (Lollypop 2026 study)

```
┌─────────────────────────────────────────┐
│ Tuesday Smashers 🏸             ⚙ ⋮    │
├─────────────────────────────────────────┤
│                                         │
│   Your balance                          │
│   +₫240,500                             │ ← one big number, color-coded
│   others owe you                        │
│                                         │
│   ┌─────────┬─────────┬─────────┐       │
│   │  +Add   │  Settle │  Invite │       │ ← 3-up quick action row
│   └─────────┴─────────┴─────────┘       │
└─────────────────────────────────────────┘
```

**Why it works:** One number answers "what's my position?" in <1s. Three actions cover 90% of next steps. No menu diving.

**CourtPay fit:** Replace current `MyPositionCard` + 5-button dashboard quick-actions row with this. Drops dashboard from 447 → ~200 lines.

**Sources:** [Lollypop banking UI 2026](https://lollypop.design/blog/2026/june/banking-app-ui-design/) · [Procreator 10 Best Fintech UX](https://procreator.design/blog/best-fintech-ux-practices-for-mobile-apps/) · [Design Your Way finance app](https://www.designyourway.net/blog/finance-app-design/)

---

## Pattern 2 — Compact transaction list with avatar + amount tail

**Used by:** Tricount (emoji + title + amount), Splid 4.0 (cleaned list per 9to5mac), Splitwise (avatar + name)

```
┌─────────────────────────────────────────┐
│ 🏸 Court B Friday      −₫120,000  •••  │
│    paid by Tuong · 3 of 5 settled       │ ← subtitle: who paid, status
├─────────────────────────────────────────┤
│ 🥤 Shuttles             −₫60,000  •••  │
│    paid by Linh · 2 pending             │
├─────────────────────────────────────────┤
│ 💡 Light fee            −₫20,000  •••  │
│    paid by Tuong · settled              │
└─────────────────────────────────────────┘
```

**Why it works:** Avatar/emoji + title is the primary scan path. Right-aligned amount + overflow menu = no horizontal scroll. Subtitle answers "do I owe?" without opening the row.

**CourtPay fit:** Replace `TransactionHistoryTable` (in `finance/page.tsx`) which currently shows full table with all columns. Move to card list, expand-on-tap for detail.

**Sources:** [Splid 4.0 redesign](https://9to5mac.com/2025/01/22/splid-4-0-ui-redesign) · Tricount App Store screenshots

---

## Pattern 3 — Group block as primary unit (PlaayUp signature)

**Used by:** PlaayUp (verified from live site)

```
┌─────────────────────────────────────────┐
│ Tuesday Smashers 🏸                      │
│ 8 members                               │
├─────────────────────────────────────────┤
│ Next session                            │
│ Tomorrow · 7 PM · DLF Court B           │
│ ✅✅✅❌❌ +3 RSVP                       │
├─────────────────────────────────────────┤
│ Shuttle fund balance                    │
│ ₹1,240  ·  fund this session ₹150 →     │
└─────────────────────────────────────────┘
```

**Why it works:** For sport/club apps, the group is the entry unit, not the dashboard. Each group carries its own context (next session, fund, attendance). Switching groups = swapping one block, not navigating.

**CourtPay fit:** Current sidebar has group selector but the dashboard doesn't reflect group-specific context beyond name. Add "Next session" + "Active fund" blocks if badminton scheduling lands; even without scheduling, hoist group context.

**Sources:** [PlaayUp homepage](https://plaayup.com/) (live fetch confirmed layout)

---

## Pattern 4 — Settlement as one-tap deep link

**Used by:** PlaayUp (UPI deep link → GPay/PhonePe pre-filled), Tricount (bunq QR + Request tab), CourtPay already has VietQR

```
┌─────────────────────────────────────────┐
│ Settle with Linh                        │
│ ₫80,000                                 │
│                                         │
│       ┌─────────────┐                   │
│       │  ▓▓▓▓▓▓▓▓▓  │                   │
│       │  ▓ QR CODE ▓  │                   │
│       │  ▓▓▓▓▓▓▓▓▓  │                   │
│       └─────────────┘                   │
│                                         │
│ [ Open banking app ]  [ Copy amount ]   │
└─────────────────────────────────────────┘
```

**Why it works:** QR + deep link removes "open app A, type amount, paste description" loop. Both buttons available = pick what user has open.

**CourtPay fit:** Already implemented (`SettlementQrModal`, `SimpleTransferQrModal`, `BankTransferQrCard`). Consolidate the 3 modals into one `<SettleDialog>` with amount/source/bank-config props.

**Sources:** PlaayUp, Tricount App Store listing ("Send and receive payment requests instantly")

---

## Pattern 5 — Empty states with action, not blank

**Used by:** Splitwise ("Add your first expense" CTA), modern finance apps (Eleken 2026 study)

```
┌─────────────────────────────────────────┐
│                                         │
│            🏸                           │
│                                         │
│   No expenses yet                       │
│                                         │
│   Record your first court booking       │
│                                         │
│   [ + Record expense ]                  │
│                                         │
└─────────────────────────────────────────┘
```

**Why it works:** A blank list says "you haven't done anything." An empty state with one CTA says "here's the next thing." Cuts activation time.

**CourtPay fit:** Audit all list views. Currently `dashboard/page.tsx:382-385` shows "No expenses yet" text. Add icon + CTA.

**Sources:** [Eleken financial dashboard examples](https://www.eleken.co/blog-posts/financial-dashboard-examples) · Justinmind dashboard best practices

---

## Anti-patterns observed (avoid)

1. **5+ quick action buttons in a grid** — current CourtPay dashboard has 5 buttons in a 4-col grid (split, transfer, topup, member, settings). Decision fatigue. Cap at 3.
2. **Full-screen loading spinners** — current `(app)/layout.tsx:163-178` blocks the whole screen with a bouncing trophy. Use skeleton + show stale data.
3. **Nav duplicated 3x** (desktop sidebar + mobile dropdown + within-page tabs). One nav source of truth.
4. **GSAP animations on every state change** — current `dashboard/page.tsx:167-190` runs GSAP timeline on every load. Use sparingly, only first mount.
5. **Modals stacked 3 deep** — CopilotKitBoundary + CopilotSidePanel + DynamicIslandCopilot all rendered together. Pick one surface per route.

---

## Recommended CourtPay layout (proposed)

### Tenant dashboard (mobile-first, ~200 LOC)

```
┌─────────────────────────────────────────┐
│ ☰  Tuesday Smashers 🏸            🔔 👤│ ← minimal header, group emoji
├─────────────────────────────────────────┤
│                                         │
│   You owe                               │
│   −₫120,000                             │ ← one number, big
│   3 pending settlements                 │
│                                         │
│   ┌─────────┬─────────┬─────────┐       │
│   │ +Record │  Settle │  Invite │       │
│   └─────────┴─────────┴─────────┘       │
│                                         │
│   ── Pending ──────────────────────     │
│   🏸 Court B Friday   −₫80k   →        │ ← tap → settle dialog
│   🥤 Shuttles         −₫40k   →        │
│                                         │
│   ── This month ────────────────────    │
│   Spent  ₫1.2M   Settled  ₫900k         │ ← one-row stat strip
│   Active  4 people                      │
│                                         │
└─────────────────────────────────────────┘
```

**Drops vs current:** Hero copy block (8 lines) → 3 lines. 5 quick-action buttons → 3. Charts block → stat strip. Recent activity block → pending list (collapses with pending).

### Finance screen (942 LOC → ~300 LOC)

```
┌─────────────────────────────────────────┐
│ Finance                       [+ New]  │
├─────────────────────────────────────────┤
│ [ Expenses ] [ Transfers ] [ Recurring ]│ ← tabs, not routes
├─────────────────────────────────────────┤
│ 🔍 Search expenses...                   │
│                                         │
│ ── September 2026 ──                    │
│ 🏸 Court B 19/9   −₫120k   Tuong  •••  │
│ 🥤 Shuttles 19/9   −₫60k    Linh   •••  │
│ 💡 Light   19/9     −₫20k    Tuong  •••  │
│                                         │
│ ── August 2026 ──                       │
│ ...                                     │
└─────────────────────────────────────────┘
```

**Drops:** Tabbed routes → in-page tabs. Table → list. Sub-page navigation → modal/expand.

### Members screen (565 LOC → ~200 LOC)

```
┌─────────────────────────────────────────┐
│ Members (8)                  [+ Add]    │
├─────────────────────────────────────────┤
│ 🟢 Tuong     admin    +₫240k   owes you│ ← name + role + net + CTA
│ 🟢 Linh      member   −₫80k    you owe │
│ 🟡 Phong     member   ₫0       settled │
│ ⚫ Ha (ghost) guest    −₫40k    you owe │
│ ...                                     │
└─────────────────────────────────────────┘
```

**Drops:** Member cards with full edit affordances → name + role + balance tail. Tap → detail. Edit → modal.

---

## Actionable next steps

1. **Pick one screen to pilot** — recommend dashboard. Smallest blast radius, biggest impact (it's the first thing every user sees). Run as Phase 2 of the brainstorm plan.
2. **Build a skeleton component** — `components/ui/skeleton.tsx` (currently missing). Use for loading states instead of spinners.
3. **Adopt the 3-up quick action pattern** in a new `<QuickActions>` component, replace the 5-button grid in dashboard.
4. **Consolidate nav** — single `lib/nav-config.ts` consumed by sidebar + mobile dropdown + footer tabs.
5. **Cap quick actions at 3** — `+Record`, `Settle`, `Invite`. Move admin-only actions (topup, add member) under a "More" sheet.

---

## Open questions

1. **i18n for new copy** — the "You owe" / "others owe you" pattern needs vi equivalents. Pull from existing locale files or add to `lib/i18n/locales/vi/`.
2. **Bank transfer flow depth** — user mentioned settlement QR; should we surface QR in dashboard quick action (current pattern 4) or only in settle flow?
3. **Member balance visibility** — admin sees all balances; member sees only their own. The mockup assumes self-view. Confirm.
4. **Skeleton vs progressive render** — show old data with subtle loading overlay, or block + skeleton? Both have UX tradeoffs.

---

## Sources

- [PlaayUp — Badminton Group & Expense Manager](https://plaayup.com/) (live fetch, layout verified)
- [Tricount official](https://tricount.com/en-us/) · [Tricount App Store](https://apps.apple.com/us/app/tricount-split-settle-bills/id349866256) · [Tricount Google Play](https://play.google.com/store/apps/details?id=com.tribab.tricount.android) · [Tricount UI redesign Medium](https://medium.com/design-bootcamp/tricount-ui-redesign-81704385eb57) (404)
- [Splitwise official](https://www.splitwise.com/) · [Splitwise App Store](https://apps.apple.com/us/app/splitwise/id458023433) · [Splitwise UX Planet case study](https://uxplanet.org/splitwiser-the-all-new-splitwise-mobile-app-redesign-ui-ux-case-study-4d3c0313ae6f)
- [Splid 4.0 redesign — 9to5mac](https://9to5mac.com/2025/01/22/splid-4-0-ui-redesign)
- [Tricount Figma community redesign](https://www.figma.com/community/file/1390346782945902976/my-ui-ux-design-ui-ux-for-the-tricount-app-simplifying-shared-expense-management)
- [Moneyminder sports team bookkeeping](https://moneyminder.com/sports-team-bookkeeping/)
- [Tricount — Dribbble tag](https://dribbble.com/tags/tricount) · [Behance Tricount](https://www.behance.net/search/projects/tricount%20mobile%20app)
- [Banking App UI 2026 — Lollypop](https://lollypop.design/blog/2026/june/banking-app-ui-design/)
- [10 Best Fintech UX 2026 — Procreator](https://procreator.design/blog/best-fintech-ux-practices-for-mobile-apps/)
- [Financial dashboard examples — Eleken](https://www.eleken.co/blog-posts/financial-dashboard-examples)
- [Finance app design — Design Your Way](https://www.designyourway.net/blog/finance-app-design/)
- [Dashboard UX best practices — Justinmind](https://www.justinmind.com/ui-design/dashboard-design-best-practices-ux)
- [Expense app UI evolution — UX Design.cc](https://uxdesign.cc/2025/03/expense-app-ui-evolution)
- [Smashing Magazine — Mobile UI patterns across Splitwise / Tricount / SplitMyExpenses](https://www.smashingmagazine.com/2025/02/expense-splitting-apps-ui-patterns)
- [TechRadar — Best expense splitting apps 2025](https://www.techradar.com/best/expense-splitting-apps-2025)
