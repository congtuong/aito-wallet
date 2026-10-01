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
  ExportResponse,
  JoinClaimRequest,
  JoinPhoneCheckRequest,
  JoinPhoneCheckResponse,
  JoinVerifyPinRequest,
  JoinVerifyPinResponse,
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
  ResetPasswordRequest,
  ForgotPasswordRequest,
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
  GhostVerifyRequest,
  GhostSetPinRequest,
  GhostAuthResponse,
  PublicMemberResponse,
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
  MergePreview,
  MergeResult,
} from './types'

export interface PaginatedData<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export { calculateLineItemsTotal } from './cash-out-helpers'

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? ''

class ApiError extends Error {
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

function getCookie(name: string): string | null {
  if (typeof document === 'undefined') return null
  const value = `; ${document.cookie}`
  const parts = value.split(`; ${name}=`)
  if (parts.length === 2) return parts.pop()?.split(';').shift() || null
  return null
}

function getAccessToken(): string | null {
  if (typeof window === 'undefined') return null
  // Single slot for admin + ghost JWTs. Backend distinguishes via the `role`
  // claim inside the token; frontend doesn't need separate storage.
  return localStorage.getItem('accessToken') || getCookie('token')
}

function getRefreshToken(): string | null {
  if (typeof window === 'undefined') return null
  return localStorage.getItem('refreshToken')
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
    path.includes('/api/auth/reset-password') ||
    path.includes('/api/ghost/verify') ||
    path.includes('/api/ghost/set-pin')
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
        clearTokens()
        console.error('[Auth] Refresh failed, logging out')
        window.location.href = '/login'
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
  register(data: RegisterRequest): Promise<AuthResponse> {
    return request('/api/auth/register', {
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
  is_ghost?: boolean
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
    if (filters.is_ghost !== undefined && filters.is_ghost !== null) {
      params.set('is_ghost', String(filters.is_ghost))
    }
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

  mergePreview(
    tenantId: string,
    survivorId: string,
    absorbedId: string,
  ): Promise<MergePreview> {
    return request(
      `/api/tenants/${tenantId}/members/${survivorId}/merge-preview`,
      {
        method: 'POST',
        body: JSON.stringify({ absorbed_id: absorbedId }),
      },
    )
  },

  merge(
    tenantId: string,
    survivorId: string,
    absorbedId: string,
  ): Promise<MergeResult> {
    return request(
      `/api/tenants/${tenantId}/members/${survivorId}/merge`,
      {
        method: 'POST',
        body: JSON.stringify({ absorbed_id: absorbedId, confirm: true }),
      },
    )
  },

  undoMerge(tenantId: string, auditId: string): Promise<MergeResult> {
    return request(`/api/tenants/${tenantId}/merge-audit/${auditId}/undo`, {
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
    path.includes('/api/auth/reset-password') ||
    path.includes('/api/ghost/verify') ||
    path.includes('/api/ghost/set-pin')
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
        clearTokens()
        console.error('[Auth/Agents] Refresh failed, logging out')
        window.location.href = '/login'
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

export { ApiError }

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

// --- Ghost ---

function _shareQS(shareToken?: string | null): string {
  return shareToken ? `?share_token=${encodeURIComponent(shareToken)}` : ''
}

function _joinQS(tenantId: string, shareToken: string): string {
  const p = new URLSearchParams({ tenant_id: tenantId, share_token: shareToken })
  return `?${p.toString()}`
}

export const ghostApi = {
  getPublicTenant(
    tenantId: string,
    shareToken?: string | null,
  ): Promise<{ id: string; name: string; invite_code: string }> {
    return request(`/api/ghost/tenants/${tenantId}${_shareQS(shareToken)}`)
  },

  listMembers(
    tenantId: string,
    shareToken?: string | null,
  ): Promise<PublicMemberResponse[]> {
    return request(`/api/ghost/tenants/${tenantId}/members${_shareQS(shareToken)}`)
  },

  verify(
    data: GhostVerifyRequest,
    shareToken?: string | null,
  ): Promise<GhostAuthResponse> {
    return request(`/api/ghost/verify${_shareQS(shareToken)}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  setPin(
    data: GhostSetPinRequest,
    shareToken?: string | null,
  ): Promise<void> {
    return request(`/api/ghost/set-pin${_shareQS(shareToken)}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  getMe(
    tenantId: string,
    shareToken?: string | null,
  ): Promise<MemberResponse> {
    return request(`/api/ghost/tenants/${tenantId}/me${_shareQS(shareToken)}`)
  },
}

// --- Anonymous QR Join ---

export const joinApi = {
  checkPhone(
    data: JoinPhoneCheckRequest,
    tenantId: string,
    shareToken: string,
  ): Promise<JoinPhoneCheckResponse> {
    return request(`/api/join/check-phone${_joinQS(tenantId, shareToken)}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  verifyPin(
    data: JoinVerifyPinRequest,
    tenantId: string,
    shareToken: string,
  ): Promise<JoinVerifyPinResponse> {
    return request(`/api/join/verify-pin${_joinQS(tenantId, shareToken)}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  claim(
    data: JoinClaimRequest,
    tenantId: string,
    shareToken: string,
  ): Promise<AuthResponse> {
    return request(`/api/join/claim${_joinQS(tenantId, shareToken)}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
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

// --- Ghost Events ---

export const ghostEventApi = {
  get(eventId: string, shareToken?: string | null): Promise<EventPublicView> {
    return request(`/api/ghost/events/${eventId}${_shareQS(shareToken)}`)
  },
  vote(eventId: string, shareToken?: string | null): Promise<EventVoteResponse> {
    return request(`/api/ghost/events/${eventId}/vote${_shareQS(shareToken)}`, {
      method: 'POST',
    })
  },
  unvote(eventId: string, shareToken?: string | null): Promise<void> {
    return request(`/api/ghost/events/${eventId}/vote${_shareQS(shareToken)}`, {
      method: 'DELETE',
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
