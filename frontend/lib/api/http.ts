// Frontend API client — one namespace per domain.

export interface PaginatedData<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? ''

/**
 * Where to send the browser when a session can no longer be refreshed.
 *
 * The transport does not know what a "guest" (PIN) session is — that is
 * a domain concern — so the caller that owns the session decides. Set it
 * once at start-up; it defaults to the login page.
 */
let logoutDestination: () => string = () => '/login'

/** Register where an unrecoverable session should land. */
export function setLogoutDestination(resolve: () => string): void {
  logoutDestination = resolve
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    /** Stable discriminator from the envelope (`email_taken`, `pin_required`, …). */
    public code?: string,
    /** Field-level validation messages keyed by field name. */
    public fields?: Record<string, string>,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

interface ApiEnvelope {
  ok: boolean
  data?: unknown
  error?: { code?: string; message?: string; fields?: unknown }
}

/**
 * True when *body* is the API envelope.
 *
 * A payload that merely contains an `ok` key is not enough: the envelope
 * also carries `data` (success) or `error` (failure).
 */
function isEnvelope(body: unknown): body is ApiEnvelope {
  if (!body || typeof body !== 'object') return false
  const candidate = body as Partial<ApiEnvelope>
  if (typeof candidate.ok !== 'boolean') return false
  return candidate.ok ? 'data' in candidate : 'error' in candidate
}

/**
 * Unwrap an enveloped body, or pass a legacy body through untouched.
 *
 * Every JSON route under `/api` answers `{ok, data}` / `{ok:false, error}`.
 * The pass-through keeps a stale deployment working during a rollout.
 */
export function unwrapEnvelope<T>(body: unknown): T {
  if (!isEnvelope(body)) return body as T
  if (body.ok) return body.data as T
  throw new ApiError(
    200,
    body.error?.message ?? body.error?.code ?? 'Request failed',
    body.error?.code,
  )
}

/** The stable discriminator of an envelope error, when present. */
export function getApiErrorCode(body: string): string | undefined {
  if (!body) return undefined
  try {
    const parsed: unknown = JSON.parse(body)
    if (!parsed || typeof parsed !== "object") return undefined
    const candidate = parsed as ApiEnvelope
    if (candidate.ok !== false) return undefined
    return candidate.error?.code
  } catch {
    return undefined
  }
}

/** Field-level validation messages, from either API envelope shape. */
export function getApiErrorFields(body: string): Record<string, string> | undefined {
  if (!body) return undefined
  try {
    const parsed = JSON.parse(body) as {
      ok?: boolean
      error?: { fields?: unknown }
      detail?: { fields?: unknown }
    }
    if (!parsed || typeof parsed !== 'object') return undefined
    return normalizeErrorFields(parsed.error?.fields ?? parsed.detail?.fields)
  } catch {
    return undefined
  }
}

/**
 * Normalise the two shapes the API uses for field errors:
 * a map (`{api_key: "This field is required."}`) from router-raised 422s, and
 * a list (`[{loc: "body.api_key", message}]`) from FastAPI validation.
 */
function normalizeErrorFields(raw: unknown): Record<string, string> | undefined {
  if (!raw || typeof raw !== 'object') return undefined

  if (Array.isArray(raw)) {
    const pairs: [string, string][] = []
    for (const item of raw) {
      if (!item || typeof item !== 'object') continue
      const entry = item as { loc?: unknown; message?: unknown }
      if (typeof entry.message !== 'string' || !entry.message) continue
      const name = String(entry.loc ?? '').split('.').filter(Boolean).pop()
      if (name) pairs.push([name, entry.message])
    }
    return pairs.length ? Object.fromEntries(pairs) : undefined
  }

  const pairs = Object.entries(raw as Record<string, unknown>).filter(
    (entry): entry is [string, string] => typeof entry[1] === 'string' && entry[1] !== '',
  )
  return pairs.length ? Object.fromEntries(pairs) : undefined
}

function getApiErrorMessage(body: string, fallback: string): string {
  if (!body) return fallback

  try {
    const parsed: unknown = JSON.parse(body)

    if (typeof parsed === 'string' && parsed) {
      return parsed
    }

    if (parsed && typeof parsed === 'object') {
      if ('ok' in parsed && parsed.ok === false) {
        // The human sentence wins for display; `code` is the fallback and
        // remains available on ApiError for branching.
        const error = (parsed as ApiEnvelope).error
        if (error?.message) return error.message
        if (error?.code) return error.code
      }

      if ('message' in parsed && typeof parsed.message === 'string' && parsed.message) {
        return parsed.message
      }

      if ('detail' in parsed) {
        if (typeof parsed.detail === 'string' && parsed.detail) {
          return parsed.detail
        }

        if (Array.isArray(parsed.detail)) {
          const messages = parsed.detail
            .map((item) => {
              if (!item || typeof item !== 'object') return null
              if ('msg' in item && typeof item.msg === 'string' && item.msg) return item.msg
              if ('message' in item && typeof item.message === 'string' && item.message) return item.message
              return null
            })
            .filter((message): message is string => Boolean(message))

          if (messages.length > 0) {
            return messages.join(', ')
          }
        }

        // FastAPI envelope: {"detail": {"code", "message", "fields"}}.
        if (typeof parsed.detail === 'object' && parsed.detail !== null) {
          const detail = parsed.detail as { message?: unknown }
          if (typeof detail.message === 'string' && detail.message) {
            return detail.message
          }
        }
      }
    }
  } catch {
    return body
  }

  return body || fallback
}

export function getCookie(name: string): string | null {
  if (typeof document === 'undefined') return null
  const value = `; ${document.cookie}`
  const parts = value.split(`; ${name}=`)
  if (parts.length === 2) return parts.pop()?.split(';').shift() || null
  return null
}

export function getAccessToken(): string | null {
  if (typeof window === 'undefined') return null
  // Single slot for the authenticated user's access token. Tokens are
  // only minted on /api/auth/login and /api/auth/register.
  return localStorage.getItem('accessToken') || getCookie('token')
}

function getRefreshToken(): string | null {
  if (typeof window === 'undefined') return null
  // OAuth users land with the refresh token only in the cookie (the backend
  // doesn't write localStorage on the /api/auth/google/callback redirect).
  // Fall back to the cookie so refresh-on-401 still works for them.
  return localStorage.getItem('refreshToken') || getCookie('refresh_token')
}

/**
 * Lifetime of the cookie `middleware.ts` gates on.
 *
 * The value is the access token, which backend routes re-verify on every
 * request, so it going stale after JWT_EXPIRE_MINUTES is expected. What has
 * to survive is the *session*: the cookie is the only session signal the
 * server-side gate can read (it cannot see localStorage). Without an expiry
 * the browser treats it as a session cookie and drops it on close, and the
 * next visit is bounced to /login while a still-valid refresh token sits
 * unused in localStorage. Matches REFRESH_TOKEN_EXPIRE_MINUTES (43200
 * minutes = 30 days) in the backend.
 */
export const SESSION_COOKIE_MAX_AGE_SECONDS = 60 * 60 * 24 * 30

/**
 * A fresh `Idempotency-Key` for one money-moving request.
 *
 * The backend records the key and replays the first result, so whatever
 * resends this request (the 401-refresh replay below, a proxy retry) must
 * resend the *same* key. Generate it once per submit, never per attempt.
 */
export function newIdempotencyKey(): string {
  const uuid = globalThis.crypto?.randomUUID?.()
  if (uuid) return uuid
  return `idem-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`
}

/** The cookie string for the session gate; `secure` off for plain http. */
export function sessionCookie(token: string, secure: boolean): string {
  return `token=${token}; path=/; Max-Age=${SESSION_COOKIE_MAX_AGE_SECONDS}; SameSite=Lax${secure ? '; Secure' : ''}`
}

/** Mirror *token* into the cookie the server-side auth gate reads. */
export function writeSessionCookie(token: string): void {
  if (typeof document === 'undefined' || !token) return
  document.cookie = sessionCookie(token, window.location.protocol === 'https:')
}

export function setTokens(access: string, refresh?: string, options?: { skipEvent?: boolean }) {
  localStorage.setItem('accessToken', access)
  if (refresh) {
    localStorage.setItem('refreshToken', refresh)
  }
  if (typeof document !== 'undefined') {
    writeSessionCookie(access)
    if (!options?.skipEvent) {
      window.dispatchEvent(new Event('auth-token-updated'))
    }
  }
}

function clearTokens() {
  localStorage.removeItem('accessToken')
  localStorage.removeItem('refreshToken')
  if (typeof document !== 'undefined') {
    document.cookie = 'token=; path=/; Max-Age=0'
    window.dispatchEvent(new Event('auth-token-updated'))
  }
}

/** The pair `/api/auth/refresh` returns; only these two fields are consumed. */
interface TokenPair {
  access_token: string
  refresh_token: string
}

let refreshPromise: Promise<TokenPair> | null = null

/**
 * Refresh the access token.
 *
 * Kept here — rather than on the auth namespace — so the shared request
 * wrappers do not have to depend on the auth namespace (which imports
 * `request` from this module — that would be a cycle).
 * Same endpoint, payload and error handling.
 */
async function refreshAuthTokens(refreshToken: string): Promise<TokenPair> {
  return request('/api/auth/refresh', {
    method: 'POST',
    body: JSON.stringify({ refresh_token: refreshToken }),
  })
}

/**
 * The pair another tab already stored, when *attempted* is no longer the
 * current refresh token. Strict one-time-use rotation means replaying the
 * old token answers 401; reusing the rotated pair keeps the shared browser
 * session alive instead of logging every tab out.
 */
function rotatedPair(attempted: string): TokenPair | null {
  const stored = getRefreshToken()
  const access = getAccessToken()
  if (!stored || stored === attempted || !access) return null
  return { access_token: access, refresh_token: stored }
}

/**
 * Refresh under a browser-wide lock so two tabs never replay the same
 * one-time-use refresh token. Browsers without the Web Locks API keep the
 * in-document dedupe only (`refreshPromise` below).
 */
async function coordinatedRefresh(refreshToken: string): Promise<TokenPair> {
  const alreadyRotated = rotatedPair(refreshToken)
  if (alreadyRotated) return alreadyRotated

  const locks = typeof navigator === 'undefined' ? undefined : navigator.locks
  if (!locks?.request) return refreshAuthTokens(refreshToken)

  return locks.request('courtpay-auth-refresh', async () => {
    // A tab that held the lock before us may have rotated the pair while we
    // waited; use its result instead of sending the dead token.
    return rotatedPair(refreshToken) ?? refreshAuthTokens(refreshToken)
  })
}

/** One in-flight refresh shared by every request in this document. */
function refreshSession(refreshToken: string): Promise<TokenPair> {
  if (!refreshPromise) {
    refreshPromise = coordinatedRefresh(refreshToken).finally(() => {
      refreshPromise = null
    })
  }
  return refreshPromise
}


export const GET_CACHE_TTL_MS = 10_000;
const getCache = new Map<string, { value: unknown; expires: number }>();
const inFlightGets = new Map<string, Promise<unknown>>();
let cacheEpoch = 0;

/** Changes whenever a write invalidates the GET cache. Hooks that keep a
 *  synchronous warm snapshot alongside the transport cache compare epochs so
 *  a mutation immediately disqualifies their snapshot. */
export function getRequestCacheEpoch(): number {
  return cacheEpoch;
}

/**
 * Share identical in-flight GETs between components and keep completed
 * responses for a short window. The owner pages mount several widgets that
 * ask for the same endpoint at once; without this the same URL is fetched two
 * to four times per navigation.
 *
 * The window is deliberately short: any write through this transport clears
 * the whole cache, but a write made elsewhere (another tab, a webhook, another
 * member's confirmation) is only masked for `GET_CACHE_TTL_MS`. Surfaces that
 * must reflect another actor's confirmation also re-fetch on focus.
 */
export async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const method = (options.method ?? "GET").toUpperCase();
  if (method !== "GET" || options.body) {
    const result = await requestInternal<T>(path, options);
    // Any write invalidates every cached GET so lists reflect the change.
    cacheEpoch += 1;
    getCache.clear();
    return result;
  }

  const key = `${method} ${path} ${getAccessToken() ?? ""}`;
  const cached = getCache.get(key) as { value: T; expires: number } | undefined;
  if (cached && cached.expires > Date.now()) return cached.value;

  // Include the epoch: a GET still in flight from before the latest write
  // resolves with pre-write data, so a post-write caller must start a new
  // request instead of joining it.
  const inFlightKey = `${cacheEpoch} ${key}`;
  const existing = inFlightGets.get(inFlightKey);
  if (existing) return existing as Promise<T>;

  const startEpoch = cacheEpoch;
  const pending = requestInternal<T>(path, options);
  inFlightGets.set(inFlightKey, pending);
  try {
    const result = await pending;
    if (startEpoch === cacheEpoch) {
      getCache.set(key, {
        value: result,
        expires: Date.now() + GET_CACHE_TTL_MS,
      });
    }
    return result;
  } finally {
    inFlightGets.delete(inFlightKey);
  }
}

/**
 * Auth endpoints whose 401 is an answer (bad credentials, dead PIN,
 * invalid reset token), not a stale access token to refresh.
 */
function isAuthEndpoint(path: string): boolean {
  return (
    path.includes('/api/auth/login') ||
    path.includes('/api/auth/register') ||
    path.includes('/api/auth/refresh') ||
    path.includes('/api/auth/ghost-login') ||
    path.includes('/api/auth/forgot-password') ||
    path.includes('/api/auth/reset-password')
  )
}

/**
 * Send *url* with the stored access token; on a 401 refresh the pair once
 * and replay the request. `tag` only shapes the log prefix (`''` for the
 * API, `'/Agents'` for the agents service).
 */
async function sendWithTokenRefresh(
  url: string,
  path: string,
  options: RequestInit,
  tag: string,
): Promise<Response> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  }
  const token = getAccessToken()
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  } else {
    console.warn(`[API${tag}] No token found for request: ${path}`)
  }

  const response = await fetch(url, { ...options, headers })
  if (response.status !== 401 || isAuthEndpoint(path)) return response

  const refreshToken = getRefreshToken()
  if (!refreshToken) return response

  try {
    console.log(`[Auth${tag}] Token expired, refreshing...`)
    const newTokens = await refreshSession(refreshToken)

    setTokens(newTokens.access_token, newTokens.refresh_token)
    console.log(`[Auth${tag}] Refresh successful, retrying request:`, path)

    headers['Authorization'] = `Bearer ${newTokens.access_token}`
    return await fetch(url, { ...options, headers })
  } catch (err) {
    // Only a definitive rejection ends the session. A 5xx or a dropped
    // connection is temporary — wiping the tokens here would turn a backend
    // restart or a flaky network into a forced re-login.
    const status = err instanceof ApiError ? err.status : 0
    if (status === 401 || status === 403) {
      clearTokens()
      console.error(`[Auth${tag}] Refresh rejected, logging out`)
      // Where to land depends on the session kind — a guest (PIN) session is
      // anchored to a tenant, not to a `users` row, and sending them to
      // /login would strand them on a form they can't use. The session owner
      // decides; the transport just redirects.
      window.location.href = logoutDestination()
    } else {
      console.error(`[Auth${tag}] Refresh failed, keeping the session`, err)
    }
    throw err
  }
}

async function requestInternal<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await sendWithTokenRefresh(
    `${API_BASE}${path}`,
    path,
    options,
    '',
  )

  if (!response.ok) {
    const body = await response.text()
    throw new ApiError(
      response.status,
      getApiErrorMessage(body, response.statusText),
      getApiErrorCode(body),
      getApiErrorFields(body),
    )
  }

  if (response.status === 204) return undefined as T

  return unwrapEnvelope<T>(await response.json())
}

// --- Agents service ---
const AGENTS_BASE = process.env.NEXT_PUBLIC_AGENTS_URL ?? ''

/** The configured agents origin, or `''` when the service is reached through
 *  the same origin (nginx routes the agents prefixes). */
export function getAgentsBaseUrl(): string {
  return AGENTS_BASE
}

export async function agentsRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await sendWithTokenRefresh(
    `${AGENTS_BASE}${path}`,
    path,
    options,
    '/Agents',
  )

  if (!response.ok) {
    const body = await response.text()
    throw new ApiError(
      response.status,
      getApiErrorMessage(body, response.statusText),
      getApiErrorCode(body),
      getApiErrorFields(body),
    )
  }

  if (response.status === 204) return undefined as T

  return unwrapEnvelope<T>(await response.json())
}
