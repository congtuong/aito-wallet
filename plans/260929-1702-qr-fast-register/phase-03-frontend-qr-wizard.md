# Phase 03 — Frontend: QR Landing Page + Wizard

## Context Links

- `frontend/app/(app)/join/page.tsx` — current invite-code join flow.
  Reference for card + gsap pattern + locale/toast usage.
- `frontend/app/(auth)/register/page.tsx` — full registration form.
  Reuse for no-match fallback (redirect with query params).
- `frontend/components/ghost/QuickSignUpCard.tsx` — compact registration
  form (similar but for ghost portal). Reuse logic, adapt shell.
- `frontend/lib/api.ts:954-988` — `ghostApi` shape. We add `joinApi` next to
  it.
- `frontend/lib/helpers/share-token.ts:40-53` — `captureShareTokenFromUrl(tenantId)`.
  Reuse to persist share_token in localStorage.
- `frontend/lib/context/auth.tsx` — `useAuth().register(...)`. We use it in the
  final step after claim.
- `frontend/lib/context/locale-context.tsx` — `useLocale()` + `t(key, vars)`.

## Overview

- **Priority:** P2
- **Status:** Pending
- **Description:** New anonymous route `/join/qr` with a multi-step wizard:
  phone → (if multi-match) tenant picker → (if ghost has_pin) PIN →
  confirm claim → email + password (only) → done. On no-match → redirect
  to existing `/register` flow with prefilled phone.
- TDD-first using Bun + Testing Library.

### Steps

```
Step 1 (phone):  Phone input → POST /api/join/check-phone
   ├─ matches=[] → router.push(`/register?phone=...&tid=...`)
   ├─ matches=[1] no-pin → Step 3 (confirm)
   ├─ matches=[1] with-pin → Step 2 (PIN)
   └─ matches=[N] → Step 1.5 (tenant picker)

Step 2 (PIN):    4-digit input → POST /api/join/verify-pin
   ├─ ok → Step 3 (confirm)
   └─ wrong → error toast + retry

Step 3 (confirm): Show "Claim profile for <Name> in <Tenant>?"
   ├─ Yes → Step 4 (email/password)
   └─ No  → back to Step 1

Step 4 (email/password): POST /api/join/claim
   └─ success → useAuth().register() (saves tokens) → router.push(`/t/<tid>`)
```

## Key Insights

- `useAuth().register()` already calls `/api/auth/register` and saves
  tokens + redirects to `/init`. The claim path returns AuthResponse
  directly, so we need a way to "store" tokens after claim. Either:
  - **A.** Reuse `useAuth().register()` after claim succeeds locally: since
    the claim endpoint already creates the user, this would create a
    duplicate. Bad.
  - **B.** Add a thin `useAuth().saveSession(authResponse)` helper. Saves
    tokens + sets user.
  - **C.** Have the claim endpoint return AuthResponse; frontend manually
    writes to localStorage and refreshes auth state.
  - **Decision:** Option B. Smallest, no auth-flow duplication. Add a
    helper to `lib/context/auth.tsx`.

- The current `(app)/join/page.tsx` uses gsap timeline. We'll reuse
  the gsap-fromTo pattern for step transitions (matches existing style).

- We do NOT call `captureShareTokenFromUrl` because the page is anonymous.
  share_token is passed in the URL on each request directly.

## Requirements

1. New page renders without auth requirement; uses locale + toast.
2. URL params: `?t=<share_token>&tid=<tenant_id>`. Invalid/missing →
   friendly error (no info leak).
3. Step state managed locally with `useState<Step>('phone' | 'tenant' |
   'pin' | 'confirm' | 'email')`.
4. Selected match stored locally. Re-pick possible from any step.
5. All API calls hit `joinApi` (new in `lib/api.ts`).
6. On claim success: store tokens via new `useAuth().saveSession()`, push
   to `/t/<tid>`.
7. On no-match: push to `/register?phone=<e164>&tid=<tid>&return=...`.
8. Tests: each step transition + API error handling.

## Architecture

```
QrJoinPage (page.tsx) -- client component, anon
  ├── QrPhoneStep
  ├── QrTenantPickerStep
  ├── QrPinStep
  ├── QrConfirmStep
  └── QrEmailStep
       │ state lifted to QrJoinPage via useState

JoinApi (lib/api.ts)
  ├── checkPhone({ phone }, tenantId, shareToken)
  ├── verifyPin({ memberId, pin }, tenantId, shareToken)
  └── claim({ memberId, email, password, name, pin? }, tenantId, shareToken)

AuthProvider
  └── saveSession(authResponse: AuthResponse) -- new
```

### SOLID

- **SRP:** Each step component owns its UI + local validation. The page owns
  orchestration.
- **OCP:** Steps are replaceable; new step = new file + state union member.
- **DIP:** Components depend on `joinApi` (interface), not raw HTTP.

## Related Code Files

### Create

- `frontend/app/(app)/join/qr/page.tsx` — page entry. Reads URL params,
  renders wizard.
- `frontend/components/join/qr/QrPhoneStep.tsx`
- `frontend/components/join/qr/QrTenantPickerStep.tsx`
- `frontend/components/join/qr/QrPinStep.tsx`
- `frontend/components/join/qr/QrConfirmStep.tsx`
- `frontend/components/join/qr/QrEmailStep.tsx`
- `frontend/components/join/qr/__tests__/QrPhoneStep.test.tsx`
- `frontend/components/join/qr/__tests__/QrEmailStep.test.tsx`

### Modify

- `frontend/lib/api.ts` — add `joinApi` (3 methods). Add `Join*` types in
  `frontend/lib/types.ts`.
- `frontend/lib/context/auth.tsx` — add `saveSession(authResponse)` to context
  value.
- `frontend/lib/context/locale-context.tsx` — add translation keys
  `join.qr.*` (no code change needed if keys auto-loaded from json).

### Translation files

- `frontend/lib/i18n/locales/en.json` — add `join.qr.*` keys.
- `frontend/lib/i18n/locales/vi.json` — Vietnamese translations.

(Read both files in cook phase to find correct key placement.)

## Tests Before

`frontend/components/join/qr/__tests__/QrPhoneStep.test.tsx`:

```ts
describe('QrPhoneStep', () => {
  it('submits phone and calls onMatches callback')
  it('shows error toast on invalid phone')
  it('handles empty matches (no ghost)')
  it('handles rate-limit 429 with friendly message')
  it('calls joinApi.checkPhone with tenantId + shareToken from props')
})

describe('QrPinStep', () => {
  it('accepts 4-digit pin and calls onVerified')
  it('rejects non-numeric input')
  it('shows error toast on wrong pin (401)')
})

describe('QrEmailStep', () => {
  it('submits and calls joinApi.claim with all fields')
  it('redirects to /t/<tid> on success')
  it('shows error on 409 email conflict')
})

describe('QrJoinPage', () => {
  it('renders phone step on mount with valid URL params')
  it('shows error for missing t/tid params')
})
```

Run with:
```bash
cd frontend && bun test components/join/qr
```
Expect RED initially.

## Implementation Steps

1. **Add types** in `frontend/lib/types.ts`:
   ```ts
   export interface JoinGhostMatch {
     tenant_id: string
     tenant_name: string
     member_id: string
     name: string
     has_pin: boolean
   }

   export interface JoinPhoneCheckResponse {
     matches: JoinGhostMatch[]
   }
   ```

2. **Add `joinApi`** in `frontend/lib/api.ts` (next to `ghostApi`):
   ```ts
   function _joinQS(tenantId: string, shareToken: string): string {
     const p = new URLSearchParams({ tenant_id: tenantId, share_token: shareToken })
     return `?${p.toString()}`
   }

   export const joinApi = {
     checkPhone(
       data: { phone: string },
       tenantId: string,
       shareToken: string,
     ): Promise<JoinPhoneCheckResponse> {
       return request(`/api/join/check-phone${_joinQS(tenantId, shareToken)}`, {
         method: 'POST',
         body: JSON.stringify(data),
       })
     },

     verifyPin(
       data: { member_id: string; pin: string },
       tenantId: string,
       shareToken: string,
     ): Promise<{ verified: true }> {
       return request(`/api/join/verify-pin${_joinQS(tenantId, shareToken)}`, {
         method: 'POST',
         body: JSON.stringify(data),
       })
     },

     claim(
       data: {
         member_id: string
         email: string
         password: string
         name: string
         pin?: string
       },
       tenantId: string,
       shareToken: string,
     ): Promise<AuthResponse> {
       return request(`/api/join/claim${_joinQS(tenantId, shareToken)}`, {
         method: 'POST',
         body: JSON.stringify(data),
       })
     },
   }
   ```

3. **Add `saveSession` to `AuthProvider`** in `frontend/lib/context/auth.tsx`:
   ```ts
   const saveSession = useCallback((resp: AuthResponse) => {
     localStorage.setItem('accessToken', resp.access_token)
     localStorage.setItem('refreshToken', resp.refresh_token)
     setAccessToken(resp.access_token)
     setRefreshToken(resp.refresh_token)
     // user state will be refreshed via existing useEffect
   }, [])
   ```
   Expose in `AuthContextValue` and `useAuth`.

4. **Build the page.** `frontend/app/(app)/join/qr/page.tsx`:
   ```tsx
   'use client'

   export default function QrJoinPage() {
     const params = useSearchParams()
     const t = params.get('t') // share_token
     const tid = params.get('tid')
     const { t: tr } = useLocale()
     const router = useRouter()
     const { saveSession } = useAuth()
     const [step, setStep] = useState<Step>('phone')
     const [matches, setMatches] = useState<JoinGhostMatch[]>([])
     const [selected, setSelected] = useState<JoinGhostMatch | null>(null)
     const [pinVerified, setPinVerified] = useState(false)

     if (!t || !tid) {
       return <ErrorCard message={tr('join.qr.invalidLink')} />
     }

     // ... step render switch
   }
   ```

5. **Build step components.** Each receives typed props. Steps render
   gsap-animated transitions (mirror `JoinPage`).

6. **Wire claims success.** On claim success:
   ```ts
   saveSession(resp)
   router.push(`/t/${tid}`)
   ```

## Tests After

Run all step + page tests. Each must pass.

## Refactor

- After green, extract shared `useJoinFlow` hook if steps grow stateful.
  Skip if no duplication.

## Success Criteria

- `bun test components/join/qr` passes.
- Manual sanity: open `/join/qr?t=valid_uuid&tid=valid_uuid` in browser;
  complete full flow with a seeded ghost + test share_token.
- No console errors. RTL axe lint clean.

## Risk Assessment

- **Token storage race** — `saveSession` must run before `router.push`
  to avoid auth guard bouncing. Verified by integration test.
- **Step-state bug** — going "back" from confirm step must clear
  `pinVerified`. Use explicit back handlers.

## Security Considerations

- Anon page. No auth cookies set.
- share_token persisted in URL only (not localStorage — that's the
  ghost-portal pattern, different surface).
- Password input uses type=password (browser-managed).
- No PII echoed back except what backend returns (name + tenant_name).

## Next Steps

- Phase 04: QR render in tenant settings + i18n + integration tests.
