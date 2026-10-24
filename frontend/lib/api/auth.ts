// Frontend API client — one namespace per domain.
import type { AuthResponse, EmailDispatchResponse, LoginRequest, ResendCodeRequest, ResetPasswordRequest, SendCodeRequest, UserResponse, VerifyCodeRequest } from '@/lib/types/auth'
import { request } from './http'

// --- Auth ---
export const authApi = {
  sendCode(data: SendCodeRequest): Promise<EmailDispatchResponse> {
    return request('/api/auth/register/send-code', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  verifyCode(data: VerifyCodeRequest): Promise<AuthResponse> {
    return request('/api/auth/register/verify-code', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  resendCode(data: ResendCodeRequest): Promise<EmailDispatchResponse> {
    return request('/api/auth/register/resend-code', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  login(data: LoginRequest): Promise<AuthResponse> {
    return request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  /**
   * PIN-based login for any active tenant member — works for ghost rows
   * (``user_id IS NULL``) and as the alternate auth for real-user members
   * who don't want to use their password. Returns the same AuthResponse
   * shape as password login so the caller can persist the session the
   * usual way.
   */
  ghostLogin(data: {
    share_token: string;
    member_id: string;
    pin: string;
  }): Promise<AuthResponse> {
    return request('/api/auth/ghost-login', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  me(): Promise<UserResponse> {
    return request('/api/auth/me')
  },

  forgotPassword(email: string): Promise<{ message: string }> {
    return request('/api/auth/forgot-password', {
      method: 'POST',
      body: JSON.stringify({ email }),
    })
  },

  resetPassword(data: ResetPasswordRequest): Promise<{ message: string }> {
    return request('/api/auth/reset-password', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
}
