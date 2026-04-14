import type {
  ActivityLogResponse,
  AISettings,
  AISettingsUpdate,
  AuthResponse,
  CashOutCreate,
  CashOutLineItemCreate,
  CashOutResponse,
  CashOutUpdate,
  DebtEntry,
  ExportResponse,
  LoginRequest,
  MemberCreate,
  MemberResponse,
  MemberUpdate,
  MonthlyBreakdown,
  NoteCreate,
  NoteResponse,
  NotificationResponse,
  PaymentCreate,
  PaymentResponse,
  PaymentVerify,
  RecurringCashOutCreate,
  RecurringCashOutResponse,
  RecurringCashOutUpdate,
  RegisterRequest,
  ReportSummary,
  TenantCreate,
  TenantJoin,
  TenantResponse,
  TenantUpdate,
  TransferCreate,
  TransferResponse,
  UserResponse,
} from './types'

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'

class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

function getToken(): string | null {
  if (typeof window === 'undefined') return null
  return localStorage.getItem('token')
}

async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  }

  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })

  if (!response.ok) {
    const body = await response.text()
    throw new ApiError(response.status, body || response.statusText)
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

  me(): Promise<UserResponse> {
    return request('/api/auth/me')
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

  list(): Promise<TenantResponse[]> {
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
}

// --- Members ---

export const memberApi = {
  list(tenantId: string): Promise<MemberResponse[]> {
    return request(`/api/tenants/${tenantId}/members`)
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
}

// --- Payments ---

export const paymentApi = {
  list(tenantId: string, params?: Record<string, string>): Promise<PaymentResponse[]> {
    const query = params ? '?' + new URLSearchParams(params).toString() : ''
    return request(`/api/tenants/${tenantId}/payments${query}`)
  },

  create(tenantId: string, data: PaymentCreate): Promise<PaymentResponse> {
    return request(`/api/tenants/${tenantId}/payments`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  verify(
    tenantId: string,
    paymentId: string,
    verifierId: string,
    data: PaymentVerify,
  ): Promise<PaymentResponse> {
    return request(
      `/api/tenants/${tenantId}/payments/${paymentId}?verifier_id=${verifierId}`,
      {
        method: 'PATCH',
        body: JSON.stringify(data),
      },
    )
  },

  listByMember(
    tenantId: string,
    memberId: string,
  ): Promise<PaymentResponse[]> {
    return request(
      `/api/tenants/${tenantId}/members/${memberId}/payments`,
    )
  },
}

// --- Cash Outs ---

export const cashOutApi = {
  list(tenantId: string, params?: Record<string, string>): Promise<CashOutResponse[]> {
    const allParams = new URLSearchParams({ tenant_id: tenantId, ...params })
    return request(`/cash-outs?${allParams.toString()}`)
  },

  create(tenantId: string, createdBy: string, data: CashOutCreate): Promise<CashOutResponse> {
    return request(`/cash-outs?tenant_id=${tenantId}&created_by=${createdBy}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  get(id: string): Promise<CashOutResponse> {
    return request(`/cash-outs/${id}`)
  },

  update(id: string, data: CashOutUpdate): Promise<CashOutResponse> {
    return request(`/cash-outs/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(id: string): Promise<void> {
    return request(`/cash-outs/${id}`, { method: 'DELETE' })
  },

  close(id: string): Promise<CashOutResponse> {
    return request(`/cash-outs/${id}/close`, { method: 'POST' })
  },

  cancel(id: string): Promise<CashOutResponse> {
    return request(`/cash-outs/${id}/cancel`, { method: 'POST' })
  },
}

// --- Cash Out Notes ---

export const noteApi = {
  list(tenantId: string, cashOutId: string): Promise<NoteResponse[]> {
    return request(`/notes?tenant_id=${tenantId}&cash_out_id=${cashOutId}`)
  },

  create(tenantId: string, cashOutId: string, authorMemberId: string, data: NoteCreate): Promise<NoteResponse> {
    return request(`/notes?tenant_id=${tenantId}&cash_out_id=${cashOutId}&author_member_id=${authorMemberId}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, cashOutId: string, noteId: string, requesterMemberId: string): Promise<void> {
    return request(`/notes/${noteId}?tenant_id=${tenantId}&cash_out_id=${cashOutId}&requester_member_id=${requesterMemberId}`, {
      method: 'DELETE',
    })
  },
}

// --- Transfers ---

export const transferApi = {
  list(tenantId: string): Promise<TransferResponse[]> {
    return request(`/transfers/${tenantId}`)
  },

  create(tenantId: string, data: TransferCreate): Promise<TransferResponse> {
    return request(`/transfers/${tenantId}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, transferId: string): Promise<void> {
    return request(`/transfers/${tenantId}/${transferId}`, {
      method: 'DELETE',
    })
  },
}

// --- Recurring ---

export const recurringApi = {
  list(tenantId: string): Promise<RecurringCashOutResponse[]> {
    return request(`/recurring?tenant_id=${tenantId}`)
  },

  create(
    tenantId: string,
    createdBy: string,
    data: RecurringCashOutCreate,
  ): Promise<RecurringCashOutResponse> {
    return request(`/recurring?tenant_id=${tenantId}&created_by=${createdBy}`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  update(
    tenantId: string,
    id: string,
    data: RecurringCashOutUpdate,
  ): Promise<RecurringCashOutResponse> {
    return request(`/recurring/${id}?tenant_id=${tenantId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, id: string): Promise<void> {
    return request(`/recurring/${id}?tenant_id=${tenantId}`, {
      method: 'DELETE',
    })
  },

  toggle(
    tenantId: string,
    id: string,
  ): Promise<RecurringCashOutResponse> {
    return request(`/recurring/${id}/toggle?tenant_id=${tenantId}`, {
      method: 'POST',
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

  debts(tenantId: string): Promise<DebtEntry[]> {
    return request(`/api/tenants/${tenantId}/reports/debts`)
  },

  exportCsv(tenantId: string): Promise<ExportResponse> {
    return request(`/api/tenants/${tenantId}/reports/export?format=csv`)
  },
}

// --- Notifications ---

export const notificationApi = {
  list(tenantId: string, memberId: string): Promise<NotificationResponse[]> {
    return request(`/notifications/${tenantId}?member_id=${memberId}`)
  },

  markRead(
    tenantId: string,
    notificationId: string,
  ): Promise<NotificationResponse> {
    return request(`/notifications/${tenantId}/${notificationId}/read`, {
      method: 'PATCH',
    })
  },

  markAllRead(tenantId: string, memberId: string): Promise<void> {
    return request(`/notifications/${tenantId}/read-all?member_id=${memberId}`, {
      method: 'POST',
    })
  },
}

// --- Activity Log ---

export const activityApi = {
  list(tenantId: string, page: number = 1, limit: number = 20): Promise<ActivityLogResponse[]> {
    return request(`/activity/${tenantId}?page=${page}&limit=${limit}`)
  },
}

// --- AI Settings ---

const AGENTS_BASE = process.env.NEXT_PUBLIC_AGENTS_URL ?? 'http://localhost:8001'

async function agentsRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  }

  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const response = await fetch(`${AGENTS_BASE}${path}`, {
    ...options,
    headers,
  })

  if (!response.ok) {
    const body = await response.text()
    throw new ApiError(response.status, body || response.statusText)
  }

  if (response.status === 204) return undefined as T

  return response.json() as Promise<T>
}

export const aiSettingsApi = {
  get(): Promise<AISettings> {
    return agentsRequest('/api/settings')
  },

  update(data: AISettingsUpdate): Promise<AISettings> {
    return agentsRequest('/api/settings', {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },

  delete(): Promise<void> {
    return agentsRequest('/api/settings', { method: 'DELETE' })
  },
}

// --- Helpers ---

export function formatVnd(amount: number): string {
  return new Intl.NumberFormat('vi-VN', {
    style: 'currency',
    currency: 'VND',
  }).format(amount)
}

export function calculateLineItemsTotal(items: CashOutLineItemCreate[]): number {
  return items.reduce((sum, item) => sum + item.quantity * item.unit_price, 0)
}

export { ApiError }
