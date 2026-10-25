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
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

function getApiErrorMessage(body: string, fallback: string): string {
  if (!body) return fallback

  try {
    const parsed: unknown = JSON.parse(body)

    if (typeof parsed === 'string' && parsed) {
      return parsed
    }

    if (parsed && typeof parsed === 'object') {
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


export async function request<T>(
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
    throw new ApiError(response.status, getApiErrorMessage(body, response.statusText))
  }

  if (response.status === 204) return undefined as T

  return response.json() as Promise<T>
}

// --- Agents service ---
const AGENTS_BASE = process.env.NEXT_PUBLIC_AGENTS_URL ?? ''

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
    throw new ApiError(response.status, getApiErrorMessage(body, response.statusText))
  }

  if (response.status === 204) return undefined as T

  return response.json() as Promise<T>
}
