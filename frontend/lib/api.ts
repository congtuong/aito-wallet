import type {
  ActivityLogResponse,
  AIProvider,
  AISettings,
  AISettingsUpdate,
  AuthResponse,
  BankConfigCreate,
  BankConfigResponse,
  BankConfigUpdate,
  BankOption,
  BankTransferQRRequest,
  BankTransferQRResponse,
  CashOutCreate,
  CashOutResponse,
  CashOutUpdate,
  DebtEntry,
  EmailDispatchResponse,
  ExportResponse,
  LoginRequest,
  MemberCreate,
  MemberResponse,
  MemberUpdate,
  MonthlyBreakdown,
  NetDebtPair,
  NoteCreate,
  NoteResponse,
  NotificationResponse,
  PaymentCreate,
  PaymentResponse,
  RecurringCashOutCreate,
  RecurringCashOutResponse,
  RecurringCashOutUpdate,
  RegisterRequest,
  ResendCodeRequest,
  ResetPasswordRequest,
  ForgotPasswordRequest,
  SendCodeRequest,
  VerifyCodeRequest,
  BulkCreateRequest,
  DebtPair,
  DebtSummaryResponse,
  AllPairsResponse,
  SettlementBatchResponse,
  SettlementConfirmRequest,
  SettlementCreateRequest,
  SettlementQrResponse,
  SettlementScope,
  ReportSummary,
  TenantCreate,
  TenantJoin,
  TenantListResponse,
  TenantResponse,
  TenantUpdate,
  TransferCreate,
  TransferOwnershipRequest,
  TransferResponse,
  UserResponse,
  UserBankAccountResponse,
  UserBankAccountUpdate,
  WebhookSecretResponse,
  TelegramLinkTokenResponse,
  TenantGroupLinkTokenResponse,
  TelegramStatusResponse,
  AgentSessionCreate,
  AgentSessionUpdate,
  AgentSessionResponse,
  AgentSessionListResponse,
  EventCreate,
  EventUpdate,
  EventListResponse,
  EventDetailResponse,
  EventVoteResponse,
  EventConvertRequest,
  EventConvertResponse,
  EventPublicView,
  EventMemberRosterResponse,
} from './types'
import { getGhostSignInPath } from './ghost-session'

export interface PaginatedData<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export { calculateLineItemsTotal } from './cash-out-helpers'

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? ''

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

/**
 * Thrown when the backend rejects a write because the user's email is not
 * verified. Pages that mutate tenant/event state should catch this and
 * route the user to `/verify-email` instead of showing a generic error.
 */
export class EmailNotVerifiedClientError extends Error {
  readonly status = 403
  readonly code = 'email_not_verified'
  constructor() {
    super('email_not_verified')
  }
}

/**
 * Wraps a write mutation so the unverified-email sentinel is surfaced
 * distinctly. The caller can branch on `instanceof EmailNotVerifiedClientError`
 * to navigate + toast, instead of inspecting raw ApiError shapes.
 */
export async function withVerifiedGuard<T>(fn: () => Promise<T>): Promise<T> {
  try {
    return await fn()
  } catch (err) {
    if (
      err instanceof ApiError &&
      err.status === 403 &&
      err.message === 'email_not_verified'
    ) {
      throw new EmailNotVerifiedClientError()
    }
    throw err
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

function getAccessToken(): string | null {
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

async function request<T>(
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
          refreshPromise = authApi.refresh(refreshToken)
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
        // A guest (PIN) session is anchored to a tenant, not to a
        // `users` row: the only way back in is the PIN page. Sending
        // them to /login would strand them on a form they can't use.
        const ghostPath = getGhostSignInPath()
        clearTokens()
        console.error('[Auth] Refresh failed, logging out')
        window.location.href = ghostPath ?? '/login'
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

  /**
   * @deprecated legacy single-step registration. The 2-step flow uses
   * `sendCode` + `verifyCode`. This entrypoint now dispatches to step 1
   * (`send_code`) for backward compat; the caller must follow up with
   * `verifyCode` (passing the 6-digit code from the email) to actually
   * create the account and receive tokens. The returned AuthResponse is
   * a placeholder — its tokens are not usable for authenticated calls.
   */
  async register(data: RegisterRequest): Promise<AuthResponse> {
    await this.sendCode({ email: data.email, name: data.name })
    return {
      access_token: '',
      refresh_token: '',
      user_id: '',
      name: data.name,
      email: data.email,
    }
  },

  /**
   * @deprecated duplicates `register`. Kept for type compat only.
   */
  registerJoin(data: RegisterRequest): Promise<AuthResponse> {
    return this.register(data)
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

  refresh(refreshToken: string): Promise<AuthResponse> {
    return request('/api/auth/refresh', {
      method: 'POST',
      body: JSON.stringify({ refresh_token: refreshToken }),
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

export const userBankAccountApi = {
  get(): Promise<UserBankAccountResponse> {
    return request('/api/auth/me/bank-account')
  },

  update(data: UserBankAccountUpdate): Promise<UserBankAccountResponse> {
    return request('/api/auth/me/bank-account', {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
}

export const webhookSecretApi = {
  get(): Promise<WebhookSecretResponse> {
    return request('/api/auth/me/webhook-secret')
  },

  regenerate(): Promise<WebhookSecretResponse> {
    return request('/api/auth/me/webhook-secret/regenerate', {
      method: 'POST',
    })
  },
}

// --- Tenants ---

export const tenantApi = {
  create(data: TenantCreate): Promise<TenantResponse> {
    return request('/api/tenants', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  list(): Promise<TenantListResponse[]> {
    return request('/api/tenants')
  },

  get(id: string): Promise<TenantResponse> {
    return request(`/api/tenants/${id}`)
  },

  update(id: string, data: TenantUpdate): Promise<TenantResponse> {
    return request(`/api/tenants/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(id: string): Promise<void> {
    return request(`/api/tenants/${id}`, { method: 'DELETE' })
  },

  join(data: TenantJoin): Promise<TenantResponse> {
    return request('/api/tenants/join', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  leave(id: string): Promise<void> {
    return request(`/api/tenants/${id}/leave`, { method: 'DELETE' })
  },

  setPin(id: string, pin: string): Promise<TenantResponse> {
    return request(`/api/tenants/${id}/pin`, {
      method: 'POST',
      body: JSON.stringify({ pin }),
    })
  },

  removePin(id: string): Promise<TenantResponse> {
    return request(`/api/tenants/${id}/pin`, {
      method: 'DELETE',
    })
  },
}

// --- Members ---

export interface MemberListFilters {
  q?: string
  role?: string
  archived?: boolean
}

export const memberApi = {
  list(
    tenantId: string,
    page: number = 1,
    page_size: number = 20,
    filters: MemberListFilters = {},
  ): Promise<PaginatedData<MemberResponse>> {
    const params = new URLSearchParams({
      page: String(page),
      page_size: String(page_size),
    })
    if (filters.q) params.set('q', filters.q)
    if (filters.role) params.set('role', filters.role)
    if (filters.archived !== undefined && filters.archived !== null) {
      params.set('archived', String(filters.archived))
    }
    return request(`/api/tenants/${tenantId}/members?${params.toString()}`)
  },

  getById(tenantId: string, memberId: string): Promise<MemberResponse> {
    return request(`/api/tenants/${tenantId}/members/${memberId}`)
  },

  create(tenantId: string, data: MemberCreate): Promise<MemberResponse> {
    return request(`/api/tenants/${tenantId}/members`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  update(
    tenantId: string,
    memberId: string,
    data: MemberUpdate,
  ): Promise<MemberResponse> {
    return request(`/api/tenants/${tenantId}/members/${memberId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, memberId: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/members/${memberId}`, {
      method: 'DELETE',
    })
  },

  listArchived(
    tenantId: string,
    params?: Record<string, string | number | boolean>,
  ): Promise<PaginatedData<MemberResponse>> {
    const allParams = new URLSearchParams()
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          allParams.append(key, String(value))
        }
      })
    }
    return request(`/api/tenants/${tenantId}/members/archived?${allParams.toString()}`)
  },

  restore(tenantId: string, memberId: string): Promise<MemberResponse> {
    return request(`/api/tenants/${tenantId}/members/${memberId}/restore`, {
      method: 'POST',
    })
  },

  /** Admin-only: generate a fresh PIN for a member. Returns the
   *  plaintext PIN — the backend never stores or returns it again. */
  resetPin(tenantId: string, memberId: string): Promise<{ member_id: string; pin: string }> {
    return request(`/api/tenants/${tenantId}/members/${memberId}/reset-pin`, {
      method: 'POST',
    })
  },
}

// --- Payments ---

export const paymentApi = {
  list(
    tenantId: string,
    params?: Record<string, string | number | boolean>
  ): Promise<PaginatedData<PaymentResponse>> {
    const allParams = new URLSearchParams()
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          allParams.append(key, String(value))
        }
      })
    }
    return request(`/api/tenants/${tenantId}/payments?${allParams.toString()}`)
  },

  create(tenantId: string, data: PaymentCreate): Promise<PaymentResponse> {
    return request(`/api/tenants/${tenantId}/payments`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  verify(tenantId: string, paymentId: string, verifierId: string): Promise<PaymentResponse> {
    return request(`/api/tenants/${tenantId}/payments/${paymentId}?verifier_id=${verifierId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: 'verified' }),
    })
  },

  reject(tenantId: string, paymentId: string, verifierId: string): Promise<PaymentResponse> {
    return request(`/api/tenants/${tenantId}/payments/${paymentId}?verifier_id=${verifierId}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: 'rejected' }),
    })
  },

  createBankTransferRequest(
    tenantId: string,
    data: BankTransferQRRequest,
  ): Promise<BankTransferQRResponse> {
    return request(`/api/tenants/${tenantId}/payments/bank-transfer-requests`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  requestReview(tenantId: string, paymentId: string): Promise<PaymentResponse> {
    return request(`/api/tenants/${tenantId}/payments/${paymentId}/request-review`, {
      method: 'POST',
    })
  },

  approvePayment(tenantId: string, paymentId: string): Promise<PaymentResponse> {
    return request(`/api/tenants/${tenantId}/payments/${paymentId}/approve`, {
      method: 'POST',
    })
  },

  rejectPayment(tenantId: string, paymentId: string): Promise<PaymentResponse> {
    return request(`/api/tenants/${tenantId}/payments/${paymentId}/reject`, {
      method: 'POST',
    })
  },
}

// --- Cash Outs ---

export const cashOutApi = {
  list(
    tenantId: string,
    params?: Record<string, string | number | boolean>
  ): Promise<PaginatedData<CashOutResponse>> {
    const allParams = new URLSearchParams()
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
          allParams.append(key, String(value))
        }
      })
    }
    return request(`/api/tenants/${tenantId}/cash-outs?${allParams.toString()}`)
  },

  create(tenantId: string, data: CashOutCreate): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  get(tenantId: string, id: string): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}`)
  },

  update(tenantId: string, id: string, data: CashOutUpdate): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}`, { method: 'DELETE' })
  },

  close(tenantId: string, id: string): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}/close`, { method: 'POST' })
  },

  cancel(tenantId: string, id: string): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${id}/cancel`, { method: 'POST' })
  },

  transferOwnership(tenantId: string, cashOutId: string, data: TransferOwnershipRequest): Promise<CashOutResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${cashOutId}/transfer-ownership`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
}

// --- Cash Out Notes ---

export const noteApi = {
  list(tenantId: string, cashOutId: string, page: number = 1, page_size: number = 20): Promise<PaginatedData<NoteResponse>> {
    return request(`/api/tenants/${tenantId}/cash-outs/${cashOutId}/notes?page=${page}&page_size=${page_size}`)
  },

  create(tenantId: string, cashOutId: string, authorMemberId: string, data: NoteCreate): Promise<NoteResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${cashOutId}/notes`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, cashOutId: string, noteId: string, requesterMemberId: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/cash-outs/${cashOutId}/notes/${noteId}`, {
      method: 'DELETE',
    })
  },
}

// --- Transfers ---

export const transferApi = {
  list(tenantId: string, page: number = 1, page_size: number = 20, status?: string, search?: string): Promise<PaginatedData<TransferResponse>> {
    const params = new URLSearchParams({ page: String(page), page_size: String(page_size) })
    if (status) params.set("status", status)
    if (search) params.set("search", search)
    return request(`/api/transfers/${tenantId}?${params}`)
  },

  debtSummary(tenantId: string): Promise<DebtSummaryResponse> {
    return request(`/api/transfers/${tenantId}/debt-summary`)
  },

  create(tenantId: string, data: TransferCreate): Promise<TransferResponse> {
    return request(`/api/transfers/${tenantId}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, transferId: string): Promise<void> {
    return request(`/api/transfers/${tenantId}/${transferId}`, {
      method: 'DELETE',
    })
  },
}

// --- Settlements ---

export const settlementApi = {
  debtPairs(tenantId: string, memberId?: string): Promise<DebtPair[]> {
    const params = new URLSearchParams()
    if (memberId) params.set('member_id', memberId)
    return request(`/api/tenants/${tenantId}/settlements/debt-pairs?${params.toString()}`)
  },

  allPairs(tenantId: string, memberId?: string): Promise<AllPairsResponse> {
    const params = new URLSearchParams()
    if (memberId) params.set('member_id', memberId)
    return request(`/api/tenants/${tenantId}/settlements/all-pairs?${params.toString()}`)
  },

  list(
    tenantId: string,
    status?: string,
    scope: SettlementScope = 'participant',
  ): Promise<SettlementBatchResponse[]> {
    const params = new URLSearchParams()
    if (status) params.set('status', status)
    params.set('scope', scope)
    return request(`/api/tenants/${tenantId}/settlements?${params.toString()}`)
  },

  create(tenantId: string, data: SettlementCreateRequest): Promise<SettlementQrResponse> {
    return request(`/api/tenants/${tenantId}/settlements`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  get(
    tenantId: string,
    batchId: string,
    scope: SettlementScope = 'participant',
  ): Promise<SettlementQrResponse> {
    const params = new URLSearchParams({ scope })
    return request(`/api/tenants/${tenantId}/settlements/${batchId}?${params.toString()}`)
  },

  confirm(tenantId: string, batchId: string, paidAmount: number): Promise<SettlementBatchResponse> {
    return request(`/api/tenants/${tenantId}/settlements/${batchId}/confirm`, {
      method: 'POST',
      body: JSON.stringify({ paid_amount: paidAmount }),
    })
  },

  simplified(tenantId: string): Promise<NetDebtPair[]> {
    return request(`/api/tenants/${tenantId}/settlements/simplified`)
  },

  bulkCreate(tenantId: string, data: BulkCreateRequest): Promise<SettlementQrResponse[]> {
    return request(`/api/tenants/${tenantId}/settlements/bulk-create`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

}

// --- Recurring ---

export const recurringApi = {
  list(tenantId: string, page: number = 1, page_size: number = 20): Promise<PaginatedData<RecurringCashOutResponse>> {
    return request(`/api/tenants/${tenantId}/recurring?page=${page}&page_size=${page_size}`)
  },

  create(
    tenantId: string,
    data: RecurringCashOutCreate,
  ): Promise<RecurringCashOutResponse> {
    return request(`/api/tenants/${tenantId}/recurring`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  update(
    tenantId: string,
    id: string,
    data: RecurringCashOutUpdate,
  ): Promise<RecurringCashOutResponse> {
    return request(`/api/tenants/${tenantId}/recurring/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/recurring/${id}`, {
      method: 'DELETE',
    })
  },

  get(tenantId: string, id: string): Promise<RecurringCashOutResponse> {
    return request(`/api/tenants/${tenantId}/recurring/${id}`)
  },

  toggle(
    tenantId: string,
    id: string,
  ): Promise<RecurringCashOutResponse> {
    return request(`/api/tenants/${tenantId}/recurring/${id}/toggle`, {
      method: 'POST',
    })
  },
}

// --- Notifications ---

export const notificationApi = {
  list(
    tenantId: string,
    unreadOnly: boolean = false,
    page: number = 1,
    page_size: number = 20,
  ): Promise<PaginatedData<NotificationResponse>> {
    return request(`/api/notifications/${tenantId}?unread_only=${String(unreadOnly)}&page=${page}&page_size=${page_size}`)
  },

  listGlobal(
    unreadOnly: boolean = false,
    page: number = 1,
    page_size: number = 20,
  ): Promise<PaginatedData<NotificationResponse>> {
    return request(`/api/notifications/me?unread_only=${String(unreadOnly)}&page=${page}&page_size=${page_size}`)
  },

  markRead(tenantId: string, notificationId: string): Promise<{ success: boolean; count: number }> {
    return request(`/api/notifications/${tenantId}/${notificationId}/read`, {
      method: 'PATCH',
    })
  },

  markReadGlobal(notificationId: string): Promise<{ success: boolean; count: number }> {
    return request(`/api/notifications/me/${notificationId}/read`, {
      method: 'PATCH',
    })
  },

  markAllRead(tenantId: string): Promise<{ success: boolean; count: number }> {
    return request(`/api/notifications/${tenantId}/read-all`, {
      method: 'POST',
    })
  },

  markAllReadGlobal(): Promise<{ success: boolean; count: number }> {
    return request(`/api/notifications/me/read-all`, {
      method: 'POST',
    })
  },

  callAction<T>(method: string, url: string, payload?: unknown): Promise<T> {
    return request(url, {
      method,
      body: payload ? JSON.stringify(payload) : undefined,
    })
  },
}

// --- Reports ---

export const reportApi = {
  summary(tenantId: string): Promise<ReportSummary> {
    return request(`/api/tenants/${tenantId}/reports/summary`)
  },

  monthly(tenantId: string): Promise<MonthlyBreakdown[]> {
    return request(`/api/tenants/${tenantId}/reports/monthly`)
  },

  debts(tenantId: string, page: number = 1, page_size: number = 20): Promise<PaginatedData<DebtEntry>> {
    return request(`/api/tenants/${tenantId}/reports/debts?page=${page}&page_size=${page_size}`)
  },

  exportCsv(tenantId: string): Promise<ExportResponse> {
    return request(`/api/tenants/${tenantId}/reports/export?format=csv`)
  },
}

// --- Activity Log ---

export interface ActivityListParams {
  page?: number
  page_size?: number
  event?: string
  actor?: string
  from?: string
  to?: string
}

export const activityApi = {
  list(
    tenantId: string,
    params: ActivityListParams | number = {},
    page_size: number = 20,
  ): Promise<PaginatedData<ActivityLogResponse>> {
    if (typeof params === 'number') {
      const qs = new URLSearchParams({
        page: String(params),
        page_size: String(page_size),
      })
      return request(`/api/activity/${tenantId}?${qs.toString()}`)
    }
    const allParams = new URLSearchParams()
    allParams.set('page', String(params.page ?? 1))
    allParams.set('page_size', String(params.page_size ?? page_size))
    if (params.event) allParams.set('event', params.event)
    if (params.actor) allParams.set('actor', params.actor)
    if (params.from) allParams.set('from', params.from)
    if (params.to) allParams.set('to', params.to)
    return request(`/api/activity/${tenantId}?${allParams.toString()}`)
  },
}

// --- AI Settings ---

const AGENTS_BASE = process.env.NEXT_PUBLIC_AGENTS_URL ?? ''

async function agentsRequest<T>(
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
          refreshPromise = authApi.refresh(refreshToken)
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
        const ghostPath = getGhostSignInPath()
        clearTokens()
        console.error('[Auth/Agents] Refresh failed, logging out')
        window.location.href = ghostPath ?? '/login'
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

type AgentKeyResponse = {
  provider: AIProvider
  masked_key: string
}

export const aiSettingsApi = {
  async get(): Promise<AISettings> {
    const keys = await agentsRequest<AgentKeyResponse[]>('/api/keys')
    const activeKey = keys[0]

    return {
      provider: activeKey?.provider ?? 'gemini',
      api_key: null,
      has_custom_key: Boolean(activeKey),
    }
  },

  async update(data: AISettingsUpdate): Promise<AISettings> {
    await agentsRequest<AgentKeyResponse>('/api/keys', {
      method: 'POST',
      body: JSON.stringify(data),
    })

    return {
      provider: data.provider,
      api_key: null,
      has_custom_key: true,
    }
  },

  delete(provider: AIProvider): Promise<void> {
    return agentsRequest(`/api/keys/${provider}`, { method: 'DELETE' })
  },
}

export const telegramApi = {
  getLinkToken(tenantId: string): Promise<TelegramLinkTokenResponse> {
    return agentsRequest(`/api/telegram/link-token?tenant_id=${tenantId}`)
  },

  getStatus(tenantId: string): Promise<TelegramStatusResponse> {
    return agentsRequest(`/api/telegram/status?tenant_id=${tenantId}`)
  },
}

export const tenantGroupApi = {
  /** Generate a single-use 10-minute token for `/link_group <token>`. */
  createGroupLinkToken(
    tenantId: string,
  ): Promise<TenantGroupLinkTokenResponse> {
    return request(
      `/api/tenants/${tenantId}/telegram/group-link-token`,
      { method: 'POST' },
    )
  },
}

// --- Helpers ---

export function formatVnd(amount: number | string | undefined): string {
  const n = Number(amount)
  if (!Number.isFinite(n)) return '0 ₫'
  return new Intl.NumberFormat('vi-VN', {
    style: 'currency',
    currency: 'VND',
  }).format(n)
}

// --- Bank Configs ---

export const bankConfigApi = {
  list(tenantId: string): Promise<BankConfigResponse[]> {
    return request(`/api/tenants/${tenantId}/bank-configs`)
  },
  get(tenantId: string, id: string): Promise<BankConfigResponse> {
    return request(`/api/tenants/${tenantId}/bank-configs/${id}`)
  },
  create(tenantId: string, data: BankConfigCreate): Promise<BankConfigResponse> {
    return request(`/api/tenants/${tenantId}/bank-configs`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
  update(tenantId: string, id: string, data: BankConfigUpdate): Promise<BankConfigResponse> {
    return request(`/api/tenants/${tenantId}/bank-configs/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
  delete(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/bank-configs/${id}`, {
      method: 'DELETE',
    })
  },
}

export const bankListApi = {
  list(): Promise<BankOption[]> {
    return request('/api/bank-list')
  },
}

// --- Agent Sessions ---

export const agentSessionApi = {
  list(tenantId: string): Promise<AgentSessionListResponse> {
    return request(`/api/t/${tenantId}/agents/sessions`)
  },

  create(tenantId: string, data: AgentSessionCreate): Promise<AgentSessionResponse> {
    return request(`/api/t/${tenantId}/agents/sessions`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  get(tenantId: string, id: string): Promise<AgentSessionResponse> {
    return request(`/api/t/${tenantId}/agents/sessions/${id}`)
  },

  update(tenantId: string, id: string, data: AgentSessionUpdate): Promise<AgentSessionResponse> {
    return request(`/api/t/${tenantId}/agents/sessions/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, id: string): Promise<void> {
    return request(`/api/t/${tenantId}/agents/sessions/${id}`, { method: 'DELETE' })
  },
}

// --- Events ---

export const eventApi = {
  list(
    tenantId: string,
    params?: Record<string, string | number | boolean>,
  ): Promise<PaginatedData<EventListResponse>> {
    const allParams = new URLSearchParams()
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== null) allParams.append(key, String(value))
      })
    }
    return request(`/api/tenants/${tenantId}/events?${allParams.toString()}`)
  },
  create(tenantId: string, data: EventCreate): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
  get(tenantId: string, id: string): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}`)
  },
  update(tenantId: string, id: string, data: EventUpdate): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
  delete(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/events/${id}`, { method: 'DELETE' })
  },
  closeVoting(tenantId: string, id: string): Promise<EventDetailResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/close-voting`, { method: 'POST' })
  },
  vote(
    tenantId: string,
    id: string,
    voteKind: 'yes' | 'no' = 'yes',
  ): Promise<EventVoteResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/vote`, {
      method: 'POST',
      body: JSON.stringify({ vote_kind: voteKind }),
    })
  },
  unvote(tenantId: string, id: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/events/${id}/vote`, { method: 'DELETE' })
  },
  /** Per-member RSVP roster for one event. */
  listMembers(tenantId: string, eventId: string): Promise<EventMemberRosterResponse> {
    return request(`/api/tenants/${tenantId}/events/${eventId}/members`)
  },
  convert(tenantId: string, id: string, data: EventConvertRequest): Promise<EventConvertResponse> {
    return request(`/api/tenants/${tenantId}/events/${id}/convert`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },
}

// --- iCal share token ---

export const shareTokenApi = {
  get(tenantId: string): Promise<{ share_token: string | null }> {
    return request(`/api/tenants/${tenantId}/share-token`)
  },
  rotate(tenantId: string): Promise<{ share_token: string }> {
    return request(`/api/tenants/${tenantId}/share-token/rotate`, {
      method: 'POST',
    })
  },
}
