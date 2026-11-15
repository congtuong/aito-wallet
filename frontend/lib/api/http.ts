// Frontend API client — one namespace per domain.
import type { AuthResponse } from '@/lib/types/auth'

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

export function setTokens(access: string, refresh?: string, options?: { skipEvent?: boolean }) {
  localStorage.setItem('accessToken', access)
  if (refresh) {
    localStorage.setItem('refreshToken', refresh)
  }
  if (typeof document !== 'undefined') {
    document.cookie = `token=${access}; path=/; SameSite=Lax`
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

let refreshPromise: Promise<AuthResponse> | null = null

/**
 * Refresh the access token.
 *
 * Kept here — rather than on the auth namespace — so the shared request
 * wrappers do not have to depend on the auth namespace (which imports
 * `request` from this module — that would be a cycle).
 * Same endpoint, payload and error handling.
 */
async function refreshAuthTokens(refreshToken: string): Promise<AuthResponse> {
  return request('/api/auth/refresh', {
    method: 'POST',
    body: JSON.stringify({ refresh_token: refreshToken }),
  })
}


const GET_CACHE_TTL_MS = 10_000;
const getCache = new Map<string, { value: unknown; expires: number }>();
const inFlightGets = new Map<string, Promise<unknown>>();
let cacheEpoch = 0;

/**
 * Share identical in-flight GETs between components. The owner pages mount
 * several widgets that ask for the same member/tenant/list endpoint at once;
 * without this, the same URL is fetched two to four times per navigation.
 *
 * Only concurrent requests are shared. Completed responses are not cached, so
 * a mutation is visible on the next request.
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

  const existing = inFlightGets.get(key);
  if (existing) return existing as Promise<T>;

  const startEpoch = cacheEpoch;
  const pending = requestInternal<T>(path, options);
  inFlightGets.set(key, pending);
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
    inFlightGets.delete(key);
  }
}

async function requestInternal<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getAccessToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  }

  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  } else {
    console.warn(`[API] No token found for request: ${path}`)
  }

  let response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })

  // Handle 401 and try to refresh
  const isAuthPath =
    path.includes('/api/auth/login') ||
    path.includes('/api/auth/register') ||
    path.includes('/api/auth/refresh') ||
    path.includes('/api/auth/forgot-password') ||
    path.includes('/api/auth/reset-password')
  if (response.status === 401 && !isAuthPath) {
    const refreshToken = getRefreshToken()
    if (refreshToken) {
      try {
        if (!refreshPromise) {
          console.log('[Auth] Token expired, refreshing...')
          refreshPromise = refreshAuthTokens(refreshToken)
        }
        const newTokens = await refreshPromise
        refreshPromise = null

        setTokens(newTokens.access_token, newTokens.refresh_token)
        console.log('[Auth] Refresh successful, retrying request:', path)

        // Retry with new token
        headers['Authorization'] = `Bearer ${newTokens.access_token}`
        response = await fetch(`${API_BASE}${path}`, {
          ...options,
          headers,
        })
      } catch (err) {
        refreshPromise = null
        // Where to land depends on the session kind — a guest (PIN)
        // session is anchored to a tenant, not to a `users` row, and
        // sending them to /login would strand them on a form they can't
        // use. The session owner decides; the transport just redirects.
        clearTokens()
        console.error('[Auth] Refresh failed, logging out')
        window.location.href = logoutDestination()
        throw err
      }
    }
  }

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
  const token = getAccessToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  }

  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  } else {
    console.warn(`[API/Agents] No token found for request: ${path}`)
  }

  let response = await fetch(`${AGENTS_BASE}${path}`, {
    ...options,
    headers,
  })

  // Handle 401 and try to refresh
  const isAuthPath =
    path.includes('/api/auth/login') ||
    path.includes('/api/auth/register') ||
    path.includes('/api/auth/refresh') ||
    path.includes('/api/auth/forgot-password') ||
    path.includes('/api/auth/reset-password')
  if (response.status === 401 && !isAuthPath) {
    const refreshToken = getRefreshToken()
    if (refreshToken) {
      try {
        if (!refreshPromise) {
          console.log('[Auth/Agents] Token expired, refreshing...')
          refreshPromise = refreshAuthTokens(refreshToken)
        }
        const newTokens = await refreshPromise
        refreshPromise = null

        setTokens(newTokens.access_token, newTokens.refresh_token)
        console.log('[Auth/Agents] Refresh successful, retrying request:', path)

        // Retry with new token
        headers['Authorization'] = `Bearer ${newTokens.access_token}`
        response = await fetch(`${AGENTS_BASE}${path}`, {
          ...options,
          headers,
        })
      } catch (err) {
        refreshPromise = null
        clearTokens()
        console.error('[Auth/Agents] Refresh failed, logging out')
        window.location.href = logoutDestination()
        throw err
      }
    }
  }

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
