import { getCookie, writeSessionCookie } from '@/lib/api/http'

/**
 * Where a session can be picked up from on a cold page load.
 *
 * Two things can hand a browser a session:
 * - `localStorage`, written by the password / verification flows;
 * - the `token` and `refresh_token` cookies, which are the *only* thing the
 *   Google OAuth callback leaves behind — it is a backend 302, so the SPA
 *   boots with empty localStorage.
 */
export interface InitialSession {
  accessToken: string | null
  refreshToken: string | null
  hasSession: boolean
}

export function readInitialSession(): InitialSession {
  if (typeof window === 'undefined') {
    return { accessToken: null, refreshToken: null, hasSession: false }
  }

  const accessToken = localStorage.getItem('accessToken') || getCookie('token')
  const refreshToken = localStorage.getItem('refreshToken') || getCookie('refresh_token')
  return {
    accessToken,
    refreshToken,
    hasSession: Boolean(accessToken),
  }
}

/**
 * Mirror the in-memory token onto the `token` cookie the server-side auth
 * gate (`middleware.ts`) reads.
 *
 * A null token never clears the cookie: on the OAuth callback the cookie *is*
 * the session, and the first render has no token in state yet (the provider
 * seeds from this very cookie). Destroying it there bounced users to
 * `/login?error=oauth_failed`. Explicit sign-out calls
 * {@link clearSessionCookies} instead.
 *
 * The write goes through `writeSessionCookie`, which sets a 30-day `Max-Age`:
 * without it the browser drops the cookie on close and the next visit is
 * bounced to /login even though the refresh token is still valid.
 */
export function syncTokenCookie(accessToken: string | null): void {
  if (!accessToken) return
  writeSessionCookie(accessToken)
}

/** Remove the cookies a backend OAuth callback (or a login) left behind. */
export function clearSessionCookies(): void {
  if (typeof document === 'undefined') return
  document.cookie = 'token=; path=/; Max-Age=0'
  document.cookie = 'refresh_token=; path=/; Max-Age=0'
}
