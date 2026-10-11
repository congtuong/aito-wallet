# Phase 04 — Frontend: QR Render in Tenant Settings + i18n + Tests

## Context Links

- `frontend/components/settings/group/GroupInfoForm.tsx` — current invite
  code copy UI. We add a new `<QrCard />` section alongside it.
- `frontend/components/settings/group/InvitePinForm.tsx` — sibling form,
  reference for placement + Tailwind conventions.
- `frontend/components/copilot/BankTransferQrRenderer.tsx:114-127` — QR
  rendering pattern with `QRCode.toDataURL`.
- `frontend/lib/env.ts` — frontend base URL helper (used to build the QR
  URL).
- `frontend/lib/i18n/locales/en.json` and `vi.json` — translation files.
- `frontend/app/(auth)/register/page.tsx` — may need to accept
  `?phone=&tid=&return=` for no-match fallback. Verify in cook.

## Overview

- **Priority:** P2
- **Status:** Pending
- **Description:** Surface the QR code in tenant settings so admins/owners
  can show it on a screen, copy the link, or rotate the share_token. Wire
  i18n keys across en + vi. Cover integration tests for full
  end-to-end success path.

## Key Insights

- `QRCode.toDataURL` from the existing `qrcode` package renders a
  base64 PNG. Reuse that pattern. (See
  `BankTransferQrRenderer.tsx:114`.)
- The QR URL is `https://<FRONTEND_URL>/join/qr?t=<share_token>&tid=<tenant_id>`.
  `FRONTEND_URL` is already in `settings` (Python) and exposed via
  `process.env.NEXT_PUBLIC_*` on the frontend. Use
  `window.location.origin` if env var absent (dev convenience).
- Rotation already exists at `/api/tenants/{id}/share-token/rotate`
  (used by `shareTokenApi.rotate`). The QR card just exposes it.
- `GroupInfoForm` is one section in the tenant settings page. Adding a
  new section means importing the new `<QrCard />` and rendering it
  below the existing form, separated by a `<Separator />`.
- Test gate: a Playwright E2E test is overkill for this PR; we cover the
  integration via Vitest-style API client mocks plus a backend
  end-to-end test in `test_join_qr.py` that drives the full
  check-phone → verify-pin → claim flow through `httpx.AsyncClient`.

## Requirements

1. QR card renders only when current user is admin/owner.
2. Shows: QR image, deep-link URL in a copyable input, "Copy link"
   button, "Open" link (`<a target="_blank">`), "Rotate token" button.
3. Rotate button calls `shareTokenApi.rotate()` and re-renders QR with
   the new token.
4. i18n: all user-facing strings go through `t()`. Add `settings.qr.*`
   keys.
5. `en.json` and `vi.json` must include the new keys with consistent
   shape.
7. No-match fallback: `/register` accepts `phone` and `tid` query
   params and prefills. If `register` page cannot accept these without
   scope creep, document as a follow-up (Phase 4 conditional).

## Architecture

```
TenantSettings page (existing)
  └── GroupInfoForm (existing)
       └── <Separator />
       └── <QrCard tenantId={...} /> (new)
             ├── QR image (QRCode.toDataURL)
             ├── URL input + Copy button
             ├── Open link
             └── Rotate button → shareTokenApi.rotate()
```

```
User scans QR → /join/qr?t=...&tid=... → wizard (Phase 03)
```

## Related Code Files

### Create

- `frontend/components/settings/group/QrCard.tsx`
- `frontend/components/settings/group/__tests__/QrCard.test.tsx`

### Modify

- `frontend/components/settings/group/GroupInfoForm.tsx` — append
  `<QrCard />` inside the existing Card or render as new sibling
  (decision in cook based on current layout).
- `frontend/lib/i18n/locales/en.json` — add `settings.qr.title`,
  `settings.qr.description`, `settings.qr.copyLink`,
  `settings.qr.rotate`, `settings.qr.openLink`,
  `join.qr.phoneTitle`, `join.qr.phoneHelp`, `join.qr.tenantTitle`,
  `join.qr.pinTitle`, `join.qr.confirmTitle`, `join.qr.confirmYes`,
  `join.qr.confirmNo`, `join.qr.emailTitle`, `join.qr.submit`,
  `join.qr.invalidLink`, `join.qr.noMatch`, `join.qr.error.rateLimit`.
- `frontend/lib/i18n/locales/vi.json` — Vietnamese translations
  (Vietnamese is primary UX per frontend AGENTS.md).
- `frontend/app/(auth)/register/page.tsx` — read `phone` + `tid` from
  query params and prefill. Conditional; if too invasive, document as
  follow-up.

## Tests Before

`frontend/components/settings/group/__tests__/QrCard.test.tsx`:

```ts
describe('QrCard', () => {
  it('renders QR image from shareTokenApi.get response')
  it('copy button writes URL to clipboard')
  it('rotate button calls shareTokenApi.rotate and re-renders')
  it('shows loading spinner while fetching token')
})
```

Plus integration test appended to `backend/tests/test_join_qr.py`:

```python
class TestJoinEndToEnd:
    async def test_full_flow_phone_pin_claim_returns_auth_tokens(...)
    async def test_full_flow_no_pin_claim_skips_verify(...)
    async def test_no_match_redirects_to_register(...)
```

## Implementation Steps

1. **Build `QrCard`**:
   ```tsx
   'use client'

   import { useEffect, useState } from 'react'
   import QRCode from 'qrcode'
   import { toast } from 'sonner'
   import { Copy, ExternalLink, RotateCw } from 'lucide-react'
   import { Button } from '@/components/ui/button'
   import { Input } from '@/components/ui/input'
   import { Label } from '@/components/ui/label'
   import { shareTokenApi } from '@/lib/api'
   import { useLocale } from '@/lib/locale-context'

   interface QrCardProps {
     tenantId: string
   }

   export function QrCard({ tenantId }: QrCardProps) {
     const { t } = useLocale()
     const [token, setToken] = useState<string | null>(null)
     const [qrUrl, setQrUrl] = useState<string | null>(null)
     const [isLoading, setIsLoading] = useState(true)

     const joinUrl = token
       ? `${window.location.origin}/join/qr?t=${token}&tid=${tenantId}`
       : null

     useEffect(() => {
       let cancelled = false
       async function load() {
         const res = await shareTokenApi.get(tenantId)
         if (!cancelled) {
           setToken(res.share_token)
           setIsLoading(false)
         }
       }
       void load()
       return () => { cancelled = true }
     }, [tenantId])

     useEffect(() => {
       if (!joinUrl) return
       QRCode.toDataURL(joinUrl, { width: 240, margin: 1 }).then(setQrUrl)
     }, [joinUrl])

     async function handleCopy() {
       if (!joinUrl) return
       await navigator.clipboard.writeText(joinUrl)
       toast.success(t('settings.qr.copied'))
     }

     async function handleRotate() {
       const res = await shareTokenApi.rotate(tenantId)
       setToken(res.share_token)
       toast.success(t('settings.qr.rotated'))
     }

     if (isLoading) return null

     return (
       <div className="space-y-2">
         <Label>{t('settings.qr.title')}</Label>
         <div className="flex flex-col items-center gap-3 rounded-2xl border p-4">
           {qrUrl ? <img src={qrUrl} alt="QR" className="h-56 w-56" /> : null}
           <div className="flex w-full items-center gap-2">
             <Input value={joinUrl ?? ''} readOnly className="font-mono text-xs" />
             <Button variant="outline" size="icon" onClick={handleCopy}>
               <Copy className="h-4 w-4" />
             </Button>
             {joinUrl ? (
               <a href={joinUrl} target="_blank" rel="noreferrer">
                 <Button variant="outline" size="icon">
                   <ExternalLink className="h-4 w-4" />
                 </Button>
               </a>
             ) : null}
           </div>
           <Button variant="outline" onClick={handleRotate}>
             <RotateCw className="mr-2 h-4 w-4" />
             {t('settings.qr.rotate')}
           </Button>
           <p className="text-xs text-muted-foreground">
             {t('settings.qr.description')}
           </p>
         </div>
       </div>
     )
   }
   ```

2. **Wire into `GroupInfoForm`** (or sibling — depends on layout):
   ```tsx
   import { QrCard } from './QrCard'
   // ...
   <Separator />
   <QrCard tenantId={tenantId} />
   ```

3. **i18n keys.** Add to `en.json`:
   ```json
   "settings.qr.title": "Share via QR",
   "settings.qr.description": "Anyone scanning this QR with their phone camera can pre-fill their phone and quickly join the group.",
   "settings.qr.copy": "Copy link",
   "settings.qr.copied": "Link copied",
   "settings.qr.rotate": "Rotate share token",
   "settings.qr.rotated": "Share token rotated. Old QR codes no longer work.",
   "settings.qr.open": "Open",
   "join.qr.invalidLink": "This QR code is invalid or expired. Ask the group admin for a new one.",
   "join.qr.phoneTitle": "Enter your phone number",
   "join.qr.phoneHelp": "We'll check if you already have a profile in any group.",
   "join.qr.tenantTitle": "Choose your group",
   "join.qr.tenantHelp": "Multiple groups matched your phone. Pick the one to claim.",
   "join.qr.pinTitle": "Enter your group PIN",
   "join.qr.confirmTitle": "Is this you?",
   "join.qr.confirmYes": "Yes, claim profile",
   "join.qr.confirmNo": "No, that's not me",
   "join.qr.emailTitle": "Set up your account",
   "join.qr.emailHelp": "Just an email and password — your name and group membership are already set.",
   "join.qr.submit": "Create account",
   "join.qr.error.rateLimit": "Too many attempts. Try again later."
   ```

   Mirror in `vi.json` with Vietnamese strings.

4. **Update register page (conditional).** Read query params at mount:
   ```tsx
   const search = useSearchParams()
   useEffect(() => {
     const phone = search.get('phone')
     if (phone) setPhone(phone)
   }, [search])
   ```
   If the page cannot accept this without scope creep, document as
   follow-up in `plan.md` → Unresolved.

## Tests After

Run:
```bash
cd frontend && bun test components/settings/group
cd backend && pytest tests/test_join_qr.py -v
```

## Refactor

- After green, consider moving QR URL builder to a tiny helper in
  `lib/qr-bank-config.ts` (sibling to bank QR config). Or new
  `lib/qr-join-config.ts` if cleaner.

## Success Criteria

- All step + card tests pass.
- End-to-end backend integration test passes.
- Manual: open settings page → see QR → scan with phone camera → land on
  `/join/qr` → complete flow.

## Risk Assessment

- **Settings page crash** — if `shareTokenApi.get` 404s (tenant without
  share_token, e.g. legacy data), show fallback "Enable share token"
  button. Defer to cook if not present.
- **Clipboard permission denied** — toast.error, do not crash.

## Security Considerations

- QR is a capability URL. Anyone with it can hit `/join/qr`. By design —
  share_token is meant to be shareable. Rotation is the revocation path.
- No secrets embedded in URL.

## Next Steps

- Optional: track QR scans via analytics event.
- Optional: separate "QR for events" (out of scope).
- Update `docs/` if user-visible flow changed (per docs-management rule).

## Documentation

- `docs/` — if a user-facing guide exists for tenant setup, append a
  short section linking to the new QR feature. Quick check in cook.