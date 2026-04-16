'use client'

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react'
import { authApi } from './api'
import type { AuthResponse, UserResponse } from './types'

interface AuthContextValue {
  user: UserResponse | null
  token: string | null
  isLoading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (
    email: string,
    password: string,
    name: string,
    phone?: string,
  ) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('token')
    }
    return null
  })
  const [user, setUser] = useState<UserResponse | null>(null)
  const [isLoading, setIsLoading] = useState(() => {
    if (typeof window !== 'undefined') {
      return !!localStorage.getItem('token')
    }
    return false
  })

  useEffect(() => {
    // Only fetch if we have a token but no user yet
    if (token && !user) {
      setIsLoading(true)
      authApi
        .me()
        .then(setUser)
        .catch(() => {
          localStorage.removeItem('token')
          setToken(null)
          setUser(null)
        })
        .finally(() => setIsLoading(false))
    } else if (!token) {
      setIsLoading(false)
      setUser(null)
    }
  }, [token, user])

  const handleAuth = useCallback(async (response: AuthResponse) => {
    setIsLoading(true)
    try {
      localStorage.setItem('token', response.token)
      setToken(response.token)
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

  const logout = useCallback(() => {
    localStorage.removeItem('token')
    setToken(null)
    setUser(null)
    setIsLoading(false)
  }, [])

  // Sync token to cookie so server-side routes (e.g. /api/copilotkit) can read it
  useEffect(() => {
    if (token) {
      document.cookie = `token=${token}; path=/; SameSite=Lax`
    } else {
      document.cookie = 'token=; path=/; Max-Age=0'
    }
  }, [token])

  return (
    <AuthContext.Provider
      value={{ user, token, isLoading, login, register, logout }}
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
