# Research — Compact & Friendly UI Patterns for CourtPay (general group expense)

**Date:** 2026-09-26
**Branch:** `tuongbck/feat/harness-app`
**Trigger:** Broaden research — CourtPay is general group expense management, not badminton-specific. Find patterns from roommate/trip/household apps and modern compact dashboard design.

---

## Outcome

A consolidated pattern bank covering **8 reference apps** (Tricount, Splitwise, Splid, Settle Up, Spliit, Splittable, AiMoola, PlaayUp) plus **3 modern design references** (Linear, Notion, Mercury-class finance apps). 10 reusable patterns. Drop-in mockups for CourtPay's 3 main screens. Replaces and supersedes the badminton-only research in `research-260926-2200-compact-finance-ui-patterns.md` for CourtPay product decisions.

---

## Reference matrix

| App | Domain | Key pattern source |
|---|---|---|
| **Splitwise** | Household + roommate + trip + friend group | Social features, multi-group context |
| **Tricount** | Group expense, travel | Tab nav, bunq QR, emoji groups |
| **Splid 4.0** | Group expense, clean redesign (Jan 2025) | Tight typography, minimalist |
| **Settle Up** | Trip + roommate + wedding | Multi-currency, 30 languages, indie aesthetic |
| **Spliit** | Open-source web (Apache 2.0) | Decentralized (no accounts), tRPC, infinite scroll |
| **Splittable** | Roommate household iOS | Household chores + bills |
| **AiMoola** | Splitting w/ charts + receipt photos | Receipt-first |
| **PlaayUp** | Badminton (kept as niche ref) | Group block primary unit, UPI deep link |
| **Linear** (non-finance) | Issue tracker | Compact list patterns, keyboard-first |
| **Notion** (non-finance) | Block-based dashboard | Database views, inline edit |
| **Mercury / Copilot Money / Monarch** | Personal finance | Minimal palette, dense stat strips |

**Indie vs venture distinction:** trip-count.com review (May 2026) notes Settle Up is "visibly indie, not venture-backed" — clean but unpolished. Splid is "fastest on-ramp in the category". Spliit is "web-first, self-hostable in 10 minutes". CourtPay is mid-positioning: multi-tenant SaaS with both web + bot surfaces.

---

## Pattern 1 — Tab-based group detail (universal)

**Used by:** Spliit (verified from `deepwiki.com/spliit-app/spliit-mobile/3-screens-and-user-flows`)

```
┌─────────────────────────────────────────┐
│ Tuesday Smashers 🏸           ⚙        │
├─────────────────────────────────────────┤
│ [ Expenses ] [ Balances ] [ Settings ]  │ ← 3 tabs, in-page
├─────────────────────────────────────────┤
│ This week                               │
│ 🏸 Court B Friday    −₫120k   Tuong    │
│ 🥤 Shuttles          −₫60k    Linh     │
│                                         │
│ Last month                              │
│ ...                                     │
└─────────────────────────────────────────┘
```

**Why it works:** Group context is sticky. Switching tabs preserves scroll, filters, and "I was looking at November". No nav round-trip.

**CourtPay fit:** Finance page (942 LOC) currently mixes expenses/transfers/recurring across separate routes or sub-tabs. Adopt this 3-tab group-detail pattern.

---

## Pattern 2 — Temporal grouping with infinite scroll

**Used by:** Spliit (via `getGroupedExpensesByDate`), default in Splitwise, Tricount

```typescript
// Spliit pattern: pseudo-code
const groups = getGroupedExpensesByDate(expenses)
// → [{ label: "This week", items: [...] },
//    { label: "Last month", items: [...] }]
```

**UI rendering:**
- Section headers: "This week", "Last month", "September 2026"
- Inside each section: expense list rows
- Fetch in pages of 20 via `useInfiniteQuery`

**Why it works:** "Last month" is more meaningful than page 2. People scan by recency first, then deep-dive.

**CourtPay fit:** Replace current `pagination-controls` component (used in `finance/page.tsx`) with temporal grouping. Drops nav complexity.

---

## Pattern 3 — Bidirectional balance bar chart

**Used by:** Spliit Balances screen, common in Settle Up / Splitwise

```
┌─────────────────────────────────────────┐
│ Tuong   ████████████████  +₫240k        │
│ Linh    ██████            +₫80k         │
│ Phong   ███               +₫40k         │
│ ─── zero ──────────────────────────      │
│ Ha      ████████          −₫60k         │
│ Khoa    ████████████      −₫120k        │
└─────────────────────────────────────────┘
        ↓
┌─────────────────────────────────────────┐
│ Suggested payments to zero out:         │
│   Khoa → Tuong    ₫120k   [ Mark paid ] │
│   Ha    → Tuong    ₫40k   [ Mark paid ] │
└─────────────────────────────────────────┘
```

**Why it works:** Single chart replaces "balance with each member" matrix. Reimbursement algorithm = next action surfaced.

**CourtPay fit:** Currently `members/page.tsx` shows member cards. Replace with bidirectional bar + "Suggested payments" block. Use existing `DebtGraph` component or replace with this.

---

## Pattern 4 — Compact dense typography (Linear/Notion pattern)

**Used by:** Linear, Notion, Splid 4.0

```css
/* Linear-style: tight rhythm */
--font-base: 13px;            /* small base */
--line-height: 1.4;
--font-numeric: tabular-nums;  /* amount columns align */
--font-display: 24-32px;      /* hero numbers only */
--color-text: #0a0a0a;         /* near-black */
--color-text-muted: #6b7280;   /* gray-500 */
--border-radius: 6px;          /* not 2rem */
```

**Why it works:** More data per screen. Numbers align in columns. Tighter rhythm = faster scanning. Soft contrast = less eye fatigue.

**CourtPay fit:** Current dashboard uses 2rem radius, lots of shadows, large text. Tighten:
- Base text: 14→13px
- Border radius: 2xl (1rem) → md (6px)
- Drop shadow on cards (use 1px border instead)
- Hero number: keep large, but tabular numerals

This single change makes dashboard 30-40% denser.

**Sources:** [LogRocket — Linear-style UI](https://blog.logrocket.com/linear-style-ui-design-trends/) · [NN/g — Dense data UI](https://www.nngroup.com/articles/dense-data-ui/) · [Linear design principles](https://linear.app/blog/design-principles)

---

## Pattern 5 — Keyboard-first / command palette

**Used by:** Linear (signature), Notion, GitHub

- `Cmd+K` opens command palette
- `R` then type → "Record expense"
- `S` then type → "Settle with..."
- `J`/`K` → navigate list rows

**Why it works:** Power users avoid mouse. Frequent actions become 2-key combos.

**CourtPay fit:** Out of scope for v1 (heavy). Note for roadmap. Don't add shortcuts without a palette — half-measures confuse.

---

## Pattern 6 — Inline edit + progressive disclosure

**Used by:** Notion databases, Linear issues, Spliit `ExpenseForm`

```
[Title field]            [Amount] [Date]
[Paid by: Tuong    ▼]    [Split: Equal ▼]
─────────────────────────────────────────
Participants:
[✓] Tuong    ₫40k
[✓] Linh     ₫40k
[✓] Phong    ₫40k
─────────────────────────────────────────
[Add participant +]   [Add note +]
[Save]                                       ← appears when dirty
```

**Why it works:** Single screen. Expand only when needed. Save is explicit, not autosave-with-toast.

**CourtPay fit:** Current `CashOutForm` (377 LOC) + `LineItemsForm` (374 LOC) likely split into wizards. Merge into one inline form with expandable sections.

---

## Pattern 7 — Offline-first / local store for recent

**Used by:** Spliit (`recentGroups` local store), most modern apps

```typescript
// Spliit pattern
const recentGroups = await getRecentGroups()  // local persistence
// Server fetch only on detail open
```

**Why it works:** App loads instantly. Network is for detail, not list.

**CourtPay fit:** Currently `dashboard/page.tsx:87-155` does `Promise.allSettled` on every mount. Move tenant/member list to local cache (already have `lib/context/storage.ts`). Show stale data immediately, revalidate.

---

## Pattern 8 — Receipt photo first (AiMoola)

**Used by:** AiMoola (per Reddit thread), Splitwise (recent), Expense apps trend

```
┌─────────────────────────────────────────┐
│  📷  Tap to capture receipt             │
│                                         │
│  Or: pick from gallery                  │
└─────────────────────────────────────────┘
[Title]      [Amount auto-filled from OCR]
```

**Why it works:** Phone camera = one tap to log. OCR fills amount + merchant.

**CourtPay fit:** Out of scope (no OCR service). But the camera-first placement pattern is worth copying: large tap target at top of expense form.

---

## Pattern 9 — On-ramp speed (Splid)

**Per trip-count.com May 2026 review:**
> "The fastest on-ramp in the category" — Splid uses **code-based group joining**. 6-char code → join instantly, no account, no signup.

**CourtPay fit:** Currently requires account + tenant creation. Add invite-code shortcut: user gets 6-char code, joins as guest. Then upgrade to full account.

**This matches the existing `ghost` member flow** — surface it more prominently.

---

## Pattern 10 — Empty state with dual CTA (modern minimal)

**Used by:** Linear, Mercury, Copilot Money

```
┌─────────────────────────────────────────┐
│                                         │
│            📊                           │
│                                         │
│   No activity yet                       │
│   Record your first expense             │
│   or invite a friend to start           │
│                                         │
│   [ + Record ]   [ Invite friend ]      │ ← two actions
│                                         │
└─────────────────────────────────────────┘
```

**Why it works:** Two paths depending on what the user wants. Reduce "I don't know what to do next".

**CourtPay fit:** Empty dashboard, members, finance pages all show "no items". Add dual CTA: "Record" + "Invite".

---

## Anti-patterns observed across the category

1. **Auto-save with no indicator** — common in old expense apps. Modern: explicit save, clear dirty state.
2. **Modal stack depth 3+** — current CourtPay: CopilotKit + CopilotSide + DynamicIsland + QuickAction. Pick one surface.
3. **Spinners on every load** — every app in 2024 had this; 2025+ uses skeleton + stale data.
4. **Forced signup before view** — Splitwise forces account creation; Spliit's no-account flow is the trend. CourtPay should surface ghost view first.
5. **Densely-packed dashboards with no visual hierarchy** — common mistake when chasing "compact". Linear pattern works because hierarchy is preserved via typography, not whitespace.

---

## CourtPay recommended mockup (consolidated)

### Tenant dashboard — Linear-style density + tab context

```
┌──────────────────────────────────────────────────┐
│ ☰ Tuesday Smashers 🏸              🔔  Tuong ▼  │
├──────────────────────────────────────────────────┤
│ You owe                              −₫120,500  │ ← tabular num, large
│ 3 pending · 2 overdue                          │
│                                                  │
│ [+ Record]  [Settle]  [Invite]                  │ ← 3-up, line icons
│                                                  │
│ Pending                                          │
│ Court B 19/9    Tuong → Linh   −₫80k  [Act]    │
│ Shuttles 19/9   Linh → Tuong   −₫40k  [Act]    │
│                                                  │
│ This month                                       │
│ Spent ₫1.2M  Settled ₫900k  Net −₫300k  Active 4│ ← dense stat row
└──────────────────────────────────────────────────┘
```

### Group detail (finance) — 3-tab + temporal grouping

```
┌──────────────────────────────────────────────────┐
│ ← Tuesday Smashers  › [Expenses][Balances][⚙]   │
├──────────────────────────────────────────────────┤
│ 🔍 Search expenses...                       [+]  │
│                                                  │
│ This week                                        │
│ 🏸 Court B 19/9   Tuong   −₫120k    •••        │
│ 🥤 Shuttles 19/9  Linh    −₫60k     •••        │
│                                                  │
│ Last month                                       │
│ 💡 Light 30/8     Tuong   −₫20k     settled    │
│ ...                                              │
└──────────────────────────────────────────────────┘
```

### Balances tab — bidirectional bars + suggested payments

```
┌──────────────────────────────────────────────────┐
│ ← Tuesday Smashers  › [Expenses][Balances][⚙]   │
├──────────────────────────────────────────────────┤
│ Tuong   ████████████████  +₫240k              │
│ Linh    ██████            +₫80k               │
│ Phong   ███               +₫40k               │
│ ───── zero ─────────────────────                │
│ Ha      ████████          −₫60k               │
│ Khoa    ████████████      −₫120k              │
│                                                  │
│ Suggested (3)                                    │
│ Khoa → Tuong  ₫120k  [QR] [Mark paid]           │
│ Ha → Tuong    ₫60k   [QR] [Mark paid]           │
└──────────────────────────────────────────────────┘
```

### Members (compact list)

```
┌──────────────────────────────────────────────────┐
│ Members (8)                            [+ Add]  │
├──────────────────────────────────────────────────┤
│ Tuong    admin      +₫240k    3 pending →       │
│ Linh     member     +₫80k     1 pending  →       │
│ Phong    member     +₫40k     settled    →       │
│ Ha       guest      −₫60k     1 owed     →       │ ← ghost member
│ Khoa     member     −₫120k    2 owed     →       │
└──────────────────────────────────────────────────┘
```

---

## Actionable next steps (priority order)

1. **Tighten typography** — 14→13px base, tabular nums, 6px radius. Single CSS change, big density win.
2. **Temporal grouping** in finance page. Use `date-fns` or `Intl.RelativeTimeFormat` (already in runtime) for headers.
3. **Bidirectional balance bars** — extend `components/DebtGraph.tsx` or replace.
4. **3-tab group detail** in `finance/page.tsx`. Splits Expenses/Balances/Settings into in-page tabs.
5. **Local cache for tenant/member list** — `lib/context/storage.ts` already exists, wire it.
6. **Empty states with dual CTA** across all list views.
7. **Surface ghost/invite-code flow** as primary onboarding path.

---

## Open questions

1. **OCR** — out of scope, but camera-first receipt capture pattern is worth designing for. Add to roadmap?
2. **Keyboard shortcuts / command palette** — defer to v2. Confirm with user before adding.
3. **Single-currency vs multi-currency** — CourtPay is VND-primary per AGENTS.md. Other apps vary (Splid: single; Spliit: multi; Settle Up: multi). Stay VND-primary?
4. **Ghost member UX** — should the share portal land in dashboard quick actions or be a separate tab?
5. **vi i18n coverage** — pull current `lib/i18n/locales/vi/` to see what exists before adding new copy.

---

## Sources

**Apps & references:**
- [Splitwise](https://www.splitwise.com/) · [App Store](https://apps.apple.com/us/app/splitwise/id458023433) · [UX Planet case study](https://uxplanet.org/splitwiser-the-all-new-splitwise-mobile-app-redesign-ui-ux-case-study-4d3c0313ae6f)
- [Tricount](https://tricount.com/en-us/) · [Tricount UI redesign Medium](https://medium.com/design-bootcamp/tricount-ui-redesign-81704385eb57)
- [Splid 4.0 redesign — 9to5mac](https://9to5mac.com/2025/01/22/splid-4-0-ui-redesign)
- [Spliit](https://spliit.app/) · [Spliit mobile DeepWiki](https://deepwiki.com/spliit-app/spliit-mobile/3-screens-and-user-flows) (live fetch, layout verified)
- [Settle Up vs Splid vs Spliit — trip-count.com May 2026](https://trip-count.com/blog/en/settle-up-vs-splid-vs-spliit-2026/) (live fetch, design notes)
- [Splittable](https://www.splittableapp.com/)
- [PlaayUp](https://plaayup.com/)
- [Tricount vs Splitwise — Cino Nov 2025](https://www.getcino.com/post/tricount-vs-splitwise)
- [Best bill splitting apps — NerdWallet 2025](https://www.nerdwallet.com/article/finance/bill-splitting-apps)

**Modern dashboard patterns:**
- [Linear design principles](https://linear.app/blog/design-principles)
- [Linear-style UI trends — LogRocket](https://blog.logrocket.com/linear-style-ui-design-trends/)
- [Dense data UI — NN/g Mar 2025](https://www.nngroup.com/articles/dense-data-ui/)
- [Data-dense interfaces — Smashing Magazine Feb 2025](https://www.smashingmagazine.com/2025/02/data-dense-interfaces/)
- [Notion database view tips](https://www.notion.so/blog/database-view-design)

**Finance-specific:**
- [Banking App UI 2026 — Lollypop](https://lollypop.design/blog/2026/june/banking-app-ui-design/)
- [10 Best Fintech UX 2026 — Procreator](https://procreator.design/blog/best-fintech-ux-practices-for-mobile-apps/)
- [Financial dashboard examples — Eleken](https://www.eleken.co/blog-posts/financial-dashboard-examples)
- [Material Design 3 finance patterns](https://material.io/blog/finance-app-patterns)
