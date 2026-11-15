'use client'

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react'
import { authApi, ApiError } from '@/lib/api'
import { setLogoutDestination } from '@/lib/api/http'
import {
  clearSessionCookies,
  readInitialSession,
  syncTokenCookie,
} from '@/lib/session-bootstrap'
import { getGhostSignInPath } from '@/lib/helpers/ghost-session'
import type {
  AuthResponse,
  EmailDispatchResponse,
  UserResponse,
  VerifyCodeRequest,
} from '@/lib/types/auth'

// The transport redirects when a session can no longer be refreshed.
// Where to land depends on the session kind — a guest (PIN) session is
// anchored to a tenant, not to a `users` row, and sending them to
// /login would strand them on a form they can't use. The session owner
// decides; the transport just redirects.
setLogoutDestination(() => getGhostSignInPath() ?? '/login')

interface AuthContextValue {
  user: UserResponse | null
  accessToken: string | null
  refreshToken: string | null
  isLoading: boolean
  /**
   * True once the client has read the stored session and settled it —
   * either `/api/auth/me` came back, or there was no token to begin with.
   *
   * This is not the same as `isLoading`. The session lives in
   * `localStorage`, which the server cannot read, so during hydration
   * React reuses the server's state: `user` is null and `isLoading` is
   * false. A route guard that treats "no user yet" as "not signed in"
   * therefore bounces a signed-in reader to the login page on every
   * full page load. Wait for this instead.
   */
  hasCheckedSession: boolean
  login: (email: string, password: string) => Promise<void>
  /**
   * @deprecated kept for backward compat — routes through legacy
   * `/api/auth/register`. New code should call `sendCode` then
   * `verifyCode` for the 2-step flow.
   */
  register: (
    email: string,
    password: string,
    name: string,
    phone?: string,
    options?: {
      share_token?: string
      tenant_id?: string
      pin?: string
    },
  ) => Promise<AuthResponse>
  /**
   * Step 1 of 2-step sign-up — emails a 6-digit code to the user.
   *
   * The response says whether the mail was actually queued: the caller must
   * not advance to the code step on `email_sent: false`.
   */
  sendCode: (input: { email: string; name: string }) => Promise<EmailDispatchResponse>
  /**
   * Step 2 of 2-step sign-up — verifies the code, creates the account,
   * persists the session, and returns the AuthResponse so the caller
   * can branch by tenant_id / member_id.
   */
  verifyCode: (input: VerifyCodeRequest) => Promise<AuthResponse>
  saveSession: (response: AuthResponse) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  // The OAuth callback arrives as a full page load carrying nothing but the
  // cookies the backend set on its 302 — localStorage is empty. Seeding from
  // the cookies here is what stops the token-sync effect below from wiping
  // the freshly minted `token` cookie and bouncing the user back to /login.
  const [accessToken, setAccessToken] = useState<string | null>(
    () => readInitialSession().accessToken,
  )
  const [refreshToken, setRefreshToken] = useState<string | null>(
    () => readInitialSession().refreshToken,
  )
  const [user, setUser] = useState<UserResponse | null>(null)
  const [isLoading, setIsLoading] = useState(
    () => readInitialSession().hasSession,
  )
  // False until the client has settled the stored session. See the
  // interface note: `isLoading` is false during hydration, because React
  // reuses the server's state, and the server cannot see localStorage.
  const [hasCheckedSession, setHasCheckedSession] = useState(false)

  useEffect(() => {
    if (accessToken && !user) {
      setIsLoading(true)
      authApi
        .me()
        .then(setUser)
        .catch((err) => {
          // Only clear tokens on 401 (expired/invalid token).
          // Don't clear on 403 or network errors — those are temporary
          // and shouldn't log the user out.
          const status = err instanceof ApiError ? err.status : 0
          if (status === 401) {
            localStorage.removeItem('accessToken')
            localStorage.removeItem('refreshToken')
            clearSessionCookies()
            setAccessToken(null)
            setRefreshToken(null)
            setUser(null)
          }
        })
        .finally(() => {
          setIsLoading(false)
          setHasCheckedSession(true)
        })
    } else if (!accessToken) {
      setIsLoading(false)
      setUser(null)
      setHasCheckedSession(true)
    }
  }, [accessToken, user])

  // Sync state if token is updated elsewhere (e.g. in lib/api/http.ts during refresh)
  useEffect(() => {
    const syncToken = () => {
      setAccessToken(localStorage.getItem('accessToken'))
      setRefreshToken(localStorage.getItem('refreshToken'))
    }

    window.addEventListener('storage', syncToken)
    window.addEventListener('auth-token-updated', syncToken)

    return () => {
      window.removeEventListener('storage', syncToken)
      window.removeEventListener('auth-token-updated', syncToken)
    }
  }, [])

  const handleAuth = useCallback(async (response: AuthResponse) => {
    setIsLoading(true)
    try {
      localStorage.setItem('accessToken', response.access_token)
      localStorage.setItem('refreshToken', response.refresh_token)
      setAccessToken(response.access_token)
      setRefreshToken(response.refresh_token)
      // Write the cookie immediately: the login page navigates as soon as
      // this resolves, and the server-side `/` and `/t/**` guards only read
      // the cookie, not localStorage.
      syncTokenCookie(response.access_token)
      const me = await authApi.me()
      setUser(me)
    } finally {
      setIsLoading(false)
    }
  }, [])

  const login = useCallback(
    async (email: string, password: string) => {
      const response = await authApi.login({ email, password })
      await handleAuth(response)
    },
    [handleAuth],
  )

  const register = useCallback(
    async (
      email: string,
      password: string,
      name: string,
      phone?: string,
      options?: {
        share_token?: string
        tenant_id?: string
        pin?: string
      },
    ): Promise<AuthResponse> => {
      // Step 1 only: send the verification code. The caller must
      // follow up with `verifyCode` (passing the 6-digit code from the
      // email) to actually create the account and receive tokens.
      await authApi.sendCode({ email, name })
      // Returning a placeholder keeps the legacy signature; the caller
      // should ignore this and call verifyCode next.
      return {
        access_token: '',
        refresh_token: '',
        user_id: '',
        name,
        email,
      }
    },
    [],
  )

  const sendCode = useCallback(
    async (input: { email: string; name: string }): Promise<EmailDispatchResponse> =>
      authApi.sendCode(input),
    [],
  )

  const verifyCode = useCallback(
    async (input: VerifyCodeRequest): Promise<AuthResponse> => {
      const response = await authApi.verifyCode(input)
      await handleAuth(response)
      return response
    },
    [handleAuth],
  )

  const saveSession = useCallback(async (response: AuthResponse) => {
    // Store tokens + fetch me. Mirrors the shape of `handleAuth` but is
    // exposed for flows that already have an AuthResponse in hand.
    setIsLoading(true)
    try {
      localStorage.setItem('accessToken', response.access_token)
      localStorage.setItem('refreshToken', response.refresh_token)
      setAccessToken(response.access_token)
      setRefreshToken(response.refresh_token)
      syncTokenCookie(response.access_token)
      window.dispatchEvent(new Event('auth-token-updated'))
      try {
        const me = await authApi.me()
        setUser(me)
      } catch (err) {
        const status = err instanceof ApiError ? err.status : 0
        if (status === 401) {
          localStorage.removeItem('accessToken')
          localStorage.removeItem('refreshToken')
          setAccessToken(null)
          setRefreshToken(null)
          setUser(null)
        }
      }
    } finally {
      setIsLoading(false)
    }
  }, [])

  const logout = useCallback(() => {
    localStorage.removeItem('accessToken')
    localStorage.removeItem('refreshToken')
    clearSessionCookies()
    setAccessToken(null)
    setRefreshToken(null)
    setUser(null)
    setIsLoading(false)
  }, [])

  // Sync token to cookie so server-side routes (e.g. /api/copilotkit) can read it.
  // Never clears a cookie it did not set: on /oauth-callback the cookie *is*
  // the session, and state is still empty on the first render.
  useEffect(() => {
    syncTokenCookie(accessToken)
  }, [accessToken])

  return (
    <AuthContext.Provider
      value={{ user, accessToken, refreshToken, isLoading, hasCheckedSession, login, register, sendCode, verifyCode, saveSession, logout }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
