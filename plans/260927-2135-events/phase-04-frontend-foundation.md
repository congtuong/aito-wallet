---
phase: 04
title: Frontend foundation — types, API, nav, i18n
depends_on: []
files_added: []
files_edited:
  - frontend/lib/types.ts
  - frontend/lib/api.ts
  - frontend/lib/nav-config.ts
  - frontend/lib/i18n/locales/en/events.ts
  - frontend/lib/i18n/locales/vi/events.ts
  - frontend/lib/i18n/locales/en/common.ts
  - frontend/lib/i18n/locales/vi/common.ts
  - frontend/lib/i18n/locales/en/dashboard.ts
  - frontend/lib/i18n/locales/vi/dashboard.ts
  - frontend/lib/i18n/locales/en/index.ts
  - frontend/lib/i18n/locales/vi/index.ts
  - frontend/components/dashboard/QuickActionsCard.tsx
---

# Phase 04 — Frontend foundation

## Goal

Wire the type system, API layer, navigation entry, and i18n dictionaries. No UI yet (phases 05-07).

## File-by-file

### `frontend/lib/types.ts` (EDIT)

Append after the existing `AgentSession*` block:

```ts
// --- Events ---

export interface EventCreate {
  title: string
  description?: string | null
  event_date?: string | null
  location?: string | null
}

export interface EventUpdate {
  title?: string
  description?: string | null
  event_date?: string | null
  location?: string | null
}

export interface EventVoteResponse {
  id: string
  event_id: string
  voter_name_snapshot: string
  voter_kind: 'member' | 'ghost'
  voted_at: string
}

export interface EventListResponse {
  id: string
  title: string
  event_date: string | null
  location: string | null
  status: 'open' | 'voting_closed' | 'converted' | 'cancelled'
  vote_count: number
  is_joined: boolean
  created_by_name: string
  created_at: string
}

export interface EventDetailResponse extends EventListResponse {
  description: string | null
  voting_closed_at: string | null
  converted_at: string | null
  cash_out_id: string | null
  host_paid_by_member_id: string | null
  votes: EventVoteResponse[]
}

export type EventSplitType = 'equal' | 'custom' | 'percentage' | 'host_pays_all'

export interface EventConvertRequest {
  paid_by_member_id: string
  title?: string | null
  category: CashOutCategory
  total_amount: number
  split_type: EventSplitType
  line_item_description?: string
  custom_amounts?: Record<string, number> | null
  percentages?: Record<string, number> | null
  notes?: string | null
}

export interface EventConvertResponse {
  event: EventDetailResponse
  cash_out_id: string
}

export interface EventPublicView {
  id: string
  title: string
  description: string | null
  event_date: string | null
  location: string | null
  status: EventListResponse['status']
  vote_count: number
  my_vote: EventVoteResponse | null
}
```

### `frontend/lib/api.ts` (EDIT)

Add two exports. Pattern: `eventApi` mirrors `cashOutApi`. `ghostEventApi` mirrors `ghostApi` style.

```ts
export const eventApi = {
  list(
    tenantId: string,
    params?: Record<string, string | number | boolean>,
  ): Promise<PaginatedData<EventListResponse>> {
    const allParams = new URLSearchParams()
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) allParams.append(key, String(value))
      })
    }
    return request(`/api/tenants/${tenantId}/events?${allParams.toString()}`)
  },
  create(tenantId: string, data: EventCreate): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
  get(tenantId: string, id: string): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}`)
  },
  update(tenantId: string, id: string, data: EventUpdate): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
  delete(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/events/${id}`, { method: 'DELETE' })
  },
  closeVoting(tenantId: string, id: string): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/close-voting`, { method: 'POST' })
  },
  vote(tenantId: string, id: string): Promise<EventVoteResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/vote`, { method: 'POST' })
  },
  unvote(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/events/${id}/vote`, { method: 'DELETE' })
  },
  convert(tenantId: string, id: string, data: EventConvertRequest): Promise<EventConvertResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/convert`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
}

export const ghostEventApi = {
  get(eventId: string): Promise<EventPublicView> {
    return request(`/api/ghost/events/${eventId}`)
  },
  vote(eventId: string): Promise<EventVoteResponse> {
    return request(`/api/ghost/events/${eventId}/vote`, { method: 'POST' })
  },
  unvote(eventId: string): Promise<void> {
    return request(`/api/ghost/events/${eventId}/vote`, { method: 'DELETE' })
  },
}
```

Also add `EventCreate`, `EventUpdate`, `EventListResponse`, `EventDetailResponse`, `EventVoteResponse`, `EventConvertRequest`, `EventConvertResponse`, `EventPublicView`, `EventSplitType` to the `import type { ... } from './types'` block at the top of `api.ts`.

### `frontend/lib/nav-config.ts` (EDIT)

Add `CalendarDays` to the `lucide-react` import. Add new nav entry to `tenantNavItems` (place after `dashboard` so events surface prominently):

```ts
{ href: `/t/${tenantId}/events`, labelKey: "common.events", icon: CalendarDays },
```

### `frontend/lib/i18n/locales/{en,vi}/events.ts` (NEW per locale; register in `index.ts`)

The codebase uses per-domain `.ts` dictionary files under `lib/i18n/locales/{en,vi}/`, not a single JSON. Create two new files plus register the namespace.

**`frontend/lib/i18n/locales/en/events.ts`** (NEW):

```ts
import { Dictionary } from "../../types";

export const events: Dictionary = {
  "events.title": "Events",
  "events.subtitle": "Plan activities, collect RSVPs, convert into shared expenses.",
  "events.newEvent": "New event",
  "events.empty.title": "No events yet",
  "events.empty.body": "Create your first event to start collecting RSVPs.",
  "events.status.open": "Open",
  "events.status.votingClosed": "Voting closed",
  "events.status.converted": "Converted",
  "events.status.cancelled": "Cancelled",
  "events.tabs.open": "Open",
  "events.tabs.votingClosed": "Closed",
  "events.tabs.converted": "Converted",
  "events.tabs.all": "All",
  "events.form.title": "Title",
  "events.form.description": "Description",
  "events.form.date": "Date",
  "events.form.location": "Location",
  "events.form.submitCreate": "Create event",
  "events.form.submitUpdate": "Save changes",
  "events.detail.host": "Hosted by",
  "events.detail.voters": "RSVPs",
  "events.detail.closeVoting": "Close voting",
  "events.detail.convert": "Convert to expense",
  "events.detail.delete": "Delete event",
  "events.detail.convertSuccess": "Expense created.",
  "events.detail.closeSuccess": "Voting closed.",
  "events.detail.deleteConfirm": "Delete this event? This cannot be undone.",
  "events.vote.join": "I'm in",
  "events.vote.joined": "Joined",
  "events.vote.retract": "Retract",
  "events.convert.title": "Convert to expense",
  "events.convert.subtitle": "Choose how to split the cost among {{count}} voters.",
  "events.convert.totalAmount": "Total amount",
  "events.convert.splitType": "Split",
  "events.convert.paidBy": "Paid by",
  "events.convert.categories": "Category",
  "events.convert.equal": "Equal",
  "events.convert.custom": "Custom amounts",
  "events.convert.percentage": "Percentage",
  "events.convert.hostPaysAll": "Host pays all",
  "events.convert.submit": "Create expense",
  "events.convert.lineItemDescription": "Line item description",
  "events.convert.notes": "Notes",
  "events.convert.noVoters": "No voters yet — closing voting with zero voters will create an empty expense.",
  "events.ghost.joinCta": "Join this event",
  "events.ghost.joinedCta": "You've joined",
  "events.ghost.retractCta": "Leave event",
  "events.ghost.loginPrompt": "Sign in with PIN to join",
};
```

**`frontend/lib/i18n/locales/vi/events.ts`** (NEW):

```ts
import { Dictionary } from "../../types";

export const events: Dictionary = {
  "events.title": "Sự kiện",
  "events.subtitle": "Lên kế hoạch hoạt động, nhận RSVP, chuyển thành chi phí chung.",
  "events.newEvent": "Tạo sự kiện",
  "events.empty.title": "Chưa có sự kiện",
  "events.empty.body": "Tạo sự kiện đầu tiên để bắt đầu nhận RSVP.",
  "events.status.open": "Đang mở",
  "events.status.votingClosed": "Đã đóng vote",
  "events.status.converted": "Đã chuyển",
  "events.status.cancelled": "Đã hủy",
  "events.tabs.open": "Đang mở",
  "events.tabs.votingClosed": "Đã đóng",
  "events.tabs.converted": "Đã chuyển",
  "events.tabs.all": "Tất cả",
  "events.form.title": "Tiêu đề",
  "events.form.description": "Mô tả",
  "events.form.date": "Ngày",
  "events.form.location": "Địa điểm",
  "events.form.submitCreate": "Tạo sự kiện",
  "events.form.submitUpdate": "Lưu thay đổi",
  "events.detail.host": "Người tổ chức",
  "events.detail.voters": "Người tham gia",
  "events.detail.closeVoting": "Đóng vote",
  "events.detail.convert": "Chuyển thành chi phí",
  "events.detail.delete": "Xóa sự kiện",
  "events.detail.convertSuccess": "Đã tạo chi phí.",
  "events.detail.closeSuccess": "Đã đóng vote.",
  "events.detail.deleteConfirm": "Xóa sự kiện này? Không thể hoàn tác.",
  "events.vote.join": "Tôi tham gia",
  "events.vote.joined": "Đã tham gia",
  "events.vote.retract": "Rút lại",
  "events.convert.title": "Chuyển thành chi phí",
  "events.convert.subtitle": "Chọn cách chia cho {{count}} người tham gia.",
  "events.convert.totalAmount": "Tổng tiền",
  "events.convert.splitType": "Chia",
  "events.convert.paidBy": "Người trả",
  "events.convert.categories": "Danh mục",
  "events.convert.equal": "Chia đều",
  "events.convert.custom": "Số tiền tùy chỉnh",
  "events.convert.percentage": "Phần trăm",
  "events.convert.hostPaysAll": "Người tổ chức chịu",
  "events.convert.submit": "Tạo chi phí",
  "events.convert.lineItemDescription": "Mô tả hạng mục",
  "events.convert.notes": "Ghi chú",
  "events.convert.noVoters": "Chưa có ai vote — đóng vote khi không có người tham gia sẽ tạo chi phí rỗng.",
  "events.ghost.joinCta": "Tham gia sự kiện",
  "events.ghost.joinedCta": "Bạn đã tham gia",
  "events.ghost.retractCta": "Rời sự kiện",
  "events.ghost.loginPrompt": "Đăng nhập bằng PIN để tham gia",
};
```

**`frontend/lib/i18n/locales/{en,vi}/index.ts`** (EDIT) — add `events` import + spread:

```ts
import { events } from "./events";
...
export const en = {
  ...,
  events,
};
```

(mirror for vi.)

### `frontend/lib/i18n/locales/{en,vi}/common.ts` (EDIT)

Add the `common.events` label key.

**en**: `'common.events': 'Events'`
**vi**: `'common.events': 'Sự kiện'`

### `frontend/lib/i18n/locales/{en,vi}/dashboard.ts` (EDIT)

Add the QuickAction entries consumed by `QuickActionsCard.tsx`:

**en** — append after `directTransfer`:

```ts
'dashboard.actions.createEvent': 'Create Event',
'dashboard.actions.collectRsvps': 'Plan + collect RSVPs',
```

**vi**:

```ts
'dashboard.actions.createEvent': 'Tạo sự kiện',
'dashboard.actions.collectRsvps': 'Lên kế hoạch + nhận RSVP',
```

### `frontend/components/dashboard/QuickActionsCard.tsx` (EDIT)

Surface "Create event" as a prominent tile alongside Split Expense / Send P2P / Settings. Visible to all tenant members (not gated by `isAdmin`).

- Add `CalendarDays` to the `lucide-react` import.
- Insert a new `<Link href={`/t/${tenantId}/events/new`}>` tile **before** the Settings tile, with `bg-violet-500/10` + `text-violet-600` accent (matches the violet badge used elsewhere for events).
- Labels: `t("dashboard.actions.createEvent")` + `t("dashboard.actions.collectRsvps")`.

Snippet:

```tsx
<Link
  href={`/t/${tenantId}/events/new`}
  className="group flex items-center gap-3 rounded-lg border border-border hover:bg-muted/50 transition-colors px-3 py-2.5 text-left"
>
  <div className="h-8 w-8 rounded-md bg-violet-500/10 flex items-center justify-center text-violet-600 shrink-0">
    <CalendarDays className="h-4 w-4" />
  </div>
  <div className="min-w-0">
    <p className="text-sm font-medium truncate">
      {t("dashboard.actions.createEvent")}
    </p>
    <p className="text-xs text-muted-foreground truncate">
      {t("dashboard.actions.collectRsvps")}
    </p>
  </div>
</Link>
```

The `grid-cols-2 sm:grid-cols-3 lg:grid-cols-4` parent automatically absorbs the extra tile. No layout changes needed.

## Acceptance

- [ ] `cd frontend && bun run lint` no new errors related to types
- [ ] `cd frontend && bun run build` exits 0
