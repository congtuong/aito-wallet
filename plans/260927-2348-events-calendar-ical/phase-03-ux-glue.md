---
phase: 03
title: UX glue — list/calendar toggle + iCal subscribe modal
depends: [02]
estimated_effort: small
---

## Outcome
The `/events` page header has a List | Calendar toggle. The `/calendar` page header has a Subscribe button.

## Scope

### Events page toggle
- `frontend/app/(app)/t/[tenantId]/events/page.tsx`:
  - Above the tab strip, add a segmented switch:
    - Left = List (default), navigates to `/t/{tenantId}/events` (current behavior).
    - Right = Calendar, navigates to `/t/{tenantId}/calendar`.
  - Active segment is highlighted. Use `usePathname()` to know which mode the user is in.
  - Keep existing tabs + card grid for List mode.

### Subscribe modal on `/calendar`
- `frontend/components/events/SubscribeIcalDialog.tsx`:
  - Props: `{tenantId: string, open: boolean, onOpenChange: (open: boolean) => void}`.
  - On open: fetch `GET /api/tenants/{tenantId}/share-token` (new backend endpoint, see below) OR pass it via a server-side prop on the calendar page. Final decision: use a small server-fetched fragment that hands the token down — no extra round-trip from the client. Token is sensitive but read-only here; rotate is a separate modal.
  - Body shows:
    - Read-only input with full URL `https://{host}/api/tenants/{tenantId}/events.ics?token={token}` — click to select all + "Copy" button.
    - "Open in Google Calendar" button → `https://calendar.google.com/calendar/render?cid={encoded_url}` deep link.
    - "Open in Apple Calendar" link → `webcal://{host}/api/tenants/{tenantId}/events.ics?token={token}` (replace `https://` with `webcal://`).
    - Help text: "Use this URL with any calendar app that supports webcal/iCal subscription. Refresh interval is up to the app."
  - Action: "Rotate token" (admin-only) → calls `POST /api/tenants/{tenantId}/share-token/rotate`, then re-fetches token and replaces URL inline. Confirm with toast.

### Server-side token fetch
- `frontend/app/(app)/t/[tenantId]/calendar/page.tsx` runs a server fetch to `internal://tenants/{tenantId}/share-token` via an existing API proxy (or call `eventService.list_share_token(tenantId)` in a server action). To keep this phase small, add a public GET endpoint `GET /api/tenants/{tenant_id}/share-token` (auth required) that returns the token string for the authed member — same response shape as rotate.
- Better: don't expose token to JS. Calendar page is server-rendered; inject token as `prop` to the dialog. Client never sees token in HTML if we use a server action to set state on submit. For copy/open deep links, token must be in DOM. **Trade-off documented**: the trade-off here is acceptable because the share token is exactly the kind of secret you'd put in a calendar URL — it's meant to be in bookmarks.
- Final: server endpoint is auth-required, returns `{share_token}`; client renders it inside the dialog.

### i18n
- `events.calendar.subscribe` "Subscribe to iCal" / "Đăng ký iCal"
- `events.calendar.subscribeHelp` "Copy this URL into any calendar app..." / "Sao chép URL..."
- `events.calendar.copyLink` "Copy" / "Sao chép"
- `events.calendar.openInGoogle` "Open in Google Calendar" / "Mở Google Calendar"
- `events.calendar.openInApple` "Open in Apple Calendar" / "Mở Apple Calendar"
- `events.calendar.rotateToken` "Rotate token" / "Xoay token"
- `events.calendar.rotateConfirm` "This invalidates the previous URL. Subscribed calendars will stop updating. Continue?" / "..."

## Files
- `frontend/components/events/SubscribeIcalDialog.tsx` — new.
- `frontend/components/events/ViewSwitchTabs.tsx` — new.
- `frontend/app/(app)/t/[tenantId]/events/page.tsx` — edit (add toggle above tab strip).
- `frontend/app/(app)/t/[tenantId]/calendar/page.tsx` — edit (add Subscribe button + fetch token).
- `frontend/lib/i18n/locales/{en,vi}/events.ts` — edit.

## Verification
- Visual smoke: visit `/events` → see toggle, click Calendar → `/calendar`. Click List → `/events`.
- `/calendar` → Subscribe button → dialog shows URL → Copy works → "Open in Google Calendar" opens a new tab pointing at Google.

## Acceptance
- Toggle works, both routes accessible from one header.
- Subscribe dialog displays correct URL with auth token.
- All i18n keys translated.
