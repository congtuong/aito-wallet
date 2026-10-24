/**
 * Guest (ghost) session helpers.
 *
 * A "ghost" is a tenant member without a `users` row — they sign in with
 * a 6-digit PIN and the backend mints a JWT whose payload carries
 * `ghost: true` and `sub = member_id`. Such a session can never use the
 * user-scoped endpoints (bank account, webhook secret, global
 * notifications), so the UI has to tell the two session kinds apart and
 * route guests back to the tenant's PIN page instead of /login.
 *
 * The JWT signature is never checked here — the backend is the only
 * authority on that. We only read a claim to pick a redirect target.
 */

import { getLastTenantId } from '../context/storage'

/**
 * Read the `ghost` claim out of a JWT payload. Returns false for
 * malformed tokens instead of throwing — an unreadable token is simply
 * not a guest session as far as the UI is concerned.
 */
export function isGhostToken(token: string | null | undefined): boolean {
  if (!token) return false
  const segment = token.split('.')[1]
  if (!segment) return false
  try {
    const base64 = segment.replace(/-/g, '+').replace(/_/g, '/')
    const padded = base64.padEnd(
      base64.length + ((4 - (base64.length % 4)) % 4),
      '=',
    )
    const payload = JSON.parse(atob(padded)) as { ghost?: unknown } | null
    return payload?.ghost === true
  } catch {
    return false
  }
}

/** True when the browser currently holds a PIN (guest) session. */
export function hasGhostSession(): boolean {
  if (typeof window === 'undefined') return false
  return isGhostToken(localStorage.getItem('accessToken'))
}

/**
 * Where a guest should land when their session can no longer be used:
 * the tenant's share landing, which carries the "Sign in with PIN"
 * entry point. Null when the session isn't a guest session or when we
 * don't remember which tenant it belongs to.
 */
export function getGhostSignInPath(): string | null {
  if (!hasGhostSession()) return null
  const tenantId = getLastTenantId()
  return tenantId ? `/t/${tenantId}/share` : null
}
