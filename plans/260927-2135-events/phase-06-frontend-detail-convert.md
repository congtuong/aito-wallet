---
phase: 06
title: Frontend detail page + convert dialog
depends_on:
  - phase-05-frontend-list-create
files_added:
  - frontend/app/(app)/t/[tenantId]/events/[id]/page.tsx
  - frontend/components/events/ConvertEventDialog.tsx
files_edited: []
---

# Phase 06 — Detail page + convert dialog

## Goal

Detail page showing event metadata + voters, with host actions (close voting, convert to expense, delete). Convert dialog reuses existing `SplitEditor`.

## File-by-file

### `frontend/components/events/ConvertEventDialog.tsx` (NEW)

Props:

```ts
interface Props {
  open: boolean
  onOpenChange: (open: boolean) => void
  tenantId: string
  eventId: string
  voters: EventVoteResponse[]
  memberLookup: Record<string, MemberResponse>  // for name display
  onSuccess: (cashOutId: string) => void
}
```

Form fields:

- `total_amount` — `<AmountInput />` from `frontend/components/forms/AmountInput.tsx`
- `split_type` — radio group (Equal / Custom / Percentage / Host pays all)
- If `split_type === 'custom'`: `<SplitEditor splitType="custom" memberIds={voterIds} ... />`
- If `split_type === 'percentage'`: `<SplitEditor splitType="percentage" ... />`
- Else: hidden (server computes equal)
- `paid_by_member_id` — `<MemberSelector />` (default: current user or host)
- `category` — Select dropdown reusing `CashOutCategory` enum
- `line_item_description` — text input (default "Event expense")
- `notes` — textarea (optional)

Submit:

```ts
const payload: EventConvertRequest = {
  paid_by_member_id,
  category,
  total_amount,
  split_type,
  line_item_description,
  custom_amounts: split_type === 'custom' ? customAmounts : undefined,
  percentages: split_type === 'percentage' ? percentages : undefined,
  notes: notes || undefined,
}
const res = await eventApi.convert(tenantId, eventId, payload)
toast.success(t('events.detail.convertSuccess'))
onSuccess(res.cash_out_id)
onOpenChange(false)
```

Validation:

- `total_amount > 0`
- `custom_amounts` sum equals `total_amount` (client-side check + server fallback)
- `percentages` sum equals 100

Reuses existing patterns from `frontend/components/CashOutForm.tsx` and `RecurringCashOutForm.tsx`.

### `frontend/app/(app)/t/[tenantId]/events/[id]/page.tsx` (NEW)

Layout (mirror `frontend/app/(app)/t/[tenantId]/finance/page.tsx` with detail panel pattern):

- Header card: title = event.title, subtitle = event date + location + hosted by, status pill.
- Metadata grid (date / location / created at / vote count / cash-out link if converted).
- Voters section: list of voters with `voter_kind` badge (member / ghost).
- Action bar (host only):
  - If `status === 'open'`: `I'm in` / `Retract` button (toggle vote), `Close voting` button (with confirm dialog), `Delete` button (with confirm).
  - If `status === 'voting_closed'`: `Convert to expense` button → opens `ConvertEventDialog`.
  - If `status === 'converted'`: link to `/t/{tenantId}/finance?cashOut={event.cash_out_id}`.
- Admin/owner: same as host (use `findCurrentTenantMember` to check `role`).

Data loading:

```ts
const [event, setEvent] = useState<EventDetailResponse | null>(null)
const [loading, setLoading] = useState(true)
useEffect(() => {
  eventApi.get(tenantId, id).then(setEvent).finally(() => setLoading(false))
}, [tenantId, id])

// For name lookup in convert dialog
const members = usePaginatedData<MemberResponse>({ fetcher: ..., pageSize: 100 })
const memberLookup = useMemo(() => Object.fromEntries(members.items.map(m => [m.id, m])), [members.items])
```

After successful action (close, convert, delete), refetch the event.

GSAP intro: mirror `finance/page.tsx` header from y=-20, content from y=20, stagger 0.06.

Convert success: navigate to `/t/{tenantId}/finance?cashOut={cash_out_id}` (deep link handled by `CashOutDetailPanel`).

## Acceptance

- [ ] Open `/t/{tenantId}/events/{id}` shows full detail with voters
- [ ] Click `I'm in` → voter list updates, badge changes to "Joined"
- [ ] Click `Close voting` (host) → status flips, `Convert` button appears
- [ ] Click `Convert` → dialog opens, submit creates CashOut + navigates to finance
- [ ] Convert with `host_pays_all` → CashOut has 0 transfers
- [ ] `cd frontend && bun run lint` exits 0
- [ ] `cd frontend && bun run build` exits 0
