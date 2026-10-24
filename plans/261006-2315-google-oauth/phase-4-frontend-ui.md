# Phase 4: Frontend UI

## Goal

- `/login` + `/register` pages render a **Continue with Google** button that links to `/api/auth/google/login?share_token=X&tenant_id=Y&pin=Z` (share context only present on register page when arrived from a share link).
- New `/oauth-callback` route consumes the cookie set by the backend + the user_info query, calls `saveSession`, routes to `/t/<tenantId>/telegram-link` (share flow) or `/t` (direct signup).
- `api.ts getRefreshToken` falls back to cookie so OAuth users still hit refresh-on-401.
- i18n keys added in en + vi.

## Files

- `frontend/app/(auth)/login/page.tsx` — insert Continue-with-Google button.
- `frontend/app/(auth)/register/page.tsx` — insert Continue-with-Google button + propagate share context.
- `frontend/app/oauth-callback/page.tsx` — **new** route at app root, NOT under `(auth)` or `(app)`.
- `frontend/app/oauth-callback/layout.tsx` — minimal layout if needed; check existing root layout.
- `frontend/lib/api.ts` — `getRefreshToken` falls back to cookie.
- `frontend/lib/i18n/locales/en/auth.ts` — add `auth.action.googleLogin`, `auth.oauth.signingIn`, `auth.oauth.errorFailed`.
- `frontend/lib/i18n/locales/vi/auth.ts` — mirror Vietnamese.

## Component shape

```tsx
// ContinueWithGoogleButton — can live inline in both pages OR extract to components/auth/
'use client'
import { useSearchParams } from 'next/navigation'

export function ContinueWithGoogleButton({ shareContext }: { shareContext?: { share_token?: string; tenant_id?: string; pin?: string } }) {
  const params = new URLSearchParams()
  if (shareContext?.share_token) params.set('share_token', shareContext.share_token)
  if (shareContext?.tenant_id) params.set('tenant_id', shareContext.tenant_id)
  if (shareContext?.pin) params.set('pin', shareContext.pin)
  const qs = params.toString()
  const href = `/api/auth/google/login${qs ? `?${qs}` : ''}`
  return (
    <a
      href={href}
      className="..."
    >
      <GoogleIcon /> Continue with Google
    </a>
  )
}
```

### Login page slot

Below the email/password form, separated by a divider. Button is a plain `<a>` (full page navigation triggers Google's 302 dance).

### Register page slot

Same — but read share context from `useSearchParams()` (the page already does this for the wizard state) and pass into the button.

### `/oauth-callback` page

```tsx
'use client'
import { useEffect } from 'react'
import { useRouter, useSearchParams } from 'next/navigation'
import { useAuth } from '@/lib/context/auth'
import { getCookie } from '@/lib/api' // export getCookie

export default function OAuthCallbackPage() {
  const router = useRouter()
  const search = useSearchParams()
  const { saveSession } = useAuth()
  useEffect(() => {
    const access = getCookie('token')
    const refresh = getCookie('refresh_token')
    const userId = search.get('user_id')
    const name = search.get('name') ?? ''
    const email = search.get('email') ?? ''
    const tenantId = search.get('tenant_id')
    const memberId = search.get('member_id')

    if (!access || !refresh || !userId) {
      router.replace('/login?error=oauth_failed')
      return
    }

    void saveSession({
      access_token: access,
      refresh_token: refresh,
      token: access,
      user_id: userId,
      name,
      email,
      tenant_id: tenantId,
      member_id: memberId,
    }).then(() => {
      if (tenantId) router.replace(`/t/${tenantId}/telegram-link`)
      else router.replace('/t')
    }).catch(() => {
      router.replace('/login?error=oauth_failed')
    })
  }, [router, search, saveSession])

  return (
    <div className="flex min-h-screen items-center justify-center">
      <p>Signing you in with Google…</p>
    </div>
  )
}
```

### `api.ts` edit

Change:
```ts
function getRefreshToken(): string | null {
  if (typeof window === 'undefined') return null
  return localStorage.getItem('refreshToken')
}
```
to:
```ts
function getRefreshToken(): string | null {
  if (typeof window === 'undefined') return null
  return localStorage.getItem('refreshToken') || getCookie('refresh_token')
}
```
Also export `getCookie` so the callback page can import it.

### i18n keys

```ts
// en
'auth.action.googleLogin': 'Continue with Google',
'auth.oauth.signingIn': 'Signing you in with Google…',
'auth.oauth.errorFailed': 'Google sign-in failed. Please try again.',

// vi
'auth.action.googleLogin': 'Tiếp tục với Google',
'auth.oauth.signingIn': 'Đang đăng nhập bằng Google…',
'auth.oauth.errorFailed': 'Đăng nhập Google thất bại. Vui lòng thử lại.',
```

## Steps

1. Extract `getCookie` to be exported from `api.ts` (currently private).
2. Patch `getRefreshToken`.
3. Add i18n keys.
4. Build `ContinueWithGoogleButton` in `frontend/components/auth/ContinueWithGoogleButton.tsx` (new).
5. Add `<ContinueWithGoogleButton />` below the email form on `/login` and `/register` pages.
6. Create `frontend/app/oauth-callback/page.tsx` (no layout needed; root layout already provides providers).

## Validation

- `bun run lint` passes.
- `bun run build` succeeds.
- Visual: login page shows button; click triggers redirect; callback page hydrates.

## Risk

- `getCookie` is currently private — exporting it is a tiny API surface addition. Alternative: duplicate the small function in the callback page. Pick export.
- The `/oauth-callback` route lives outside `(auth)` and `(app)` because it shouldn't render the AppShell; root layout provides only providers, which is what we need.
- If `useSearchParams` triggers Suspense boundary requirement in Next.js 16, wrap the page in `<Suspense fallback={...}>`.
