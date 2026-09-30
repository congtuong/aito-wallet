'use client'

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react'
import { authApi, ApiError } from './api'
import type { AuthResponse, UserResponse } from './types'

/** Decode the `role` claim from a JWT without verifying it. Used only to
 * decide which UI fetches to issue (e.g. skip /api/auth/me for ghost
 * sessions). Trust comes from the server-side signature check. */
function jwtRole(token: string | null): string | null {
  if (!token) return null
  const parts = token.split('.')
  if (parts.length < 2) return null
  try {
    const payload = JSON.parse(atob(parts[1].replace(/-/g, '+').replace(/_/g, '/')))
    return typeof payload.role === 'string' ? payload.role : null
  } catch {
    return null
  }
}

interface AuthContextValue {
  user: UserResponse | null
  accessToken: string | null
  refreshToken: string | null
  isLoading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (
    email: string,
    password: string,
    name: string,
    phone?: string,
  ) => Promise<void>
  saveSession: (response: AuthResponse) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [accessToken, setAccessToken] = useState<string | null>(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('accessToken')
    }
    return null
  })
  const [refreshToken, setRefreshToken] = useState<string | null>(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('refreshToken')
    }
    return null
  })
  const [user, setUser] = useState<UserResponse | null>(null)
  const [isLoading, setIsLoading] = useState(() => {
    if (typeof window !== 'undefined') {
      return !!localStorage.getItem('accessToken')
    }
    return false
  })

  useEffect(() => {
    // Only fetch /me for non-ghost tokens. Ghost JWTs live in the same
    // `accessToken` slot but the backend rejects /me for them with 403,
    // so we skip the call entirely to avoid a wasted round trip + a
    // confusing log entry.
    const role = jwtRole(accessToken)

    if (accessToken && !user && role !== 'ghost') {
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
            setAccessToken(null)
            setRefreshToken(null)
            setUser(null)
          }
        })
        .finally(() => setIsLoading(false))
    } else if (!accessToken) {
      setIsLoading(false)
      setUser(null)
    }
  }, [accessToken, user])

  // Sync state if token is updated elsewhere (e.g. in lib/api.ts during refresh)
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
    ) => {
      const response = await authApi.register({
        email,
        password,
        name,
        phone,
      })
      await handleAuth(response)
    },
    [handleAuth],
  )

  const saveSession = useCallback(async (response: AuthResponse) => {
    // Store tokens + fetch me. Used by flows where the backend already
    // returned an AuthResponse (e.g. /api/join/claim). Mirrors the
    // shape of `handleAuth` but without re-fetching tokens.
    setIsLoading(true)
    try {
      localStorage.setItem('accessToken', response.access_token)
      localStorage.setItem('refreshToken', response.refresh_token)
      setAccessToken(response.access_token)
      setRefreshToken(response.refresh_token)
      window.dispatchEvent(new Event('auth-token-updated'))
      try {
        const me = await authApi.me()
        setUser(me)
      } catch (err) {
        const status =
          err instanceof ApiError ? err.status : 0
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
    setAccessToken(null)
    setRefreshToken(null)
    setUser(null)
    setIsLoading(false)
  }, [])

  // Sync token to cookie so server-side routes (e.g. /api/copilotkit) can read it
  useEffect(() => {
    if (accessToken) {
      document.cookie = `token=${accessToken}; path=/; SameSite=Lax`
    } else {
      document.cookie = 'token=; path=/; Max-Age=0'
    }
  }, [accessToken])

  return (
    <AuthContext.Provider
      value={{ user, accessToken, refreshToken, isLoading, login, register, saveSession, logout }}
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
