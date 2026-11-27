// Frontend API client — one namespace per domain.
import type { AllPairsResponse, BulkCreateRequest, DebtPair, NetDebtPair, SettlementBatchResponse, SettlementCreateRequest, SettlementPaymentRequestResponse, SettlementQrResponse, SettlementScope } from '@/components/members/types/settlement'
import { newIdempotencyKey, request } from '@/lib/api/http'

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

  createNet(tenantId: string, data: SettlementCreateRequest): Promise<SettlementQrResponse> {
    return request(`/api/tenants/${tenantId}/settlements`, {
      method: 'POST',
      body: JSON.stringify({ ...data, net: true }),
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

  confirm(
    tenantId: string,
    batchId: string,
    paidAmount: number,
    notificationId?: string,
    idempotencyKey?: string,
  ): Promise<SettlementBatchResponse> {
    const query = notificationId
      ? `?notification_id=${encodeURIComponent(notificationId)}`
      : ''
    return request(
      `/api/tenants/${tenantId}/settlements/${batchId}/confirm${query}`,
      {
        method: 'POST',
        // Generate one only when the caller has none: a retried confirm must
        // reuse the key, or the server cannot tell it from a second instalment.
        headers: { 'Idempotency-Key': idempotencyKey ?? newIdempotencyKey() },
        body: JSON.stringify({ paid_amount: paidAmount }),
      },
    )
  },

  simplified(tenantId: string): Promise<NetDebtPair[]> {
    return request(`/api/tenants/${tenantId}/settlements/simplified`)
  },

  /** Email the debtor the QR for this batch (creditor or staff only). */
  requestPayment(
    tenantId: string,
    batchId: string,
  ): Promise<SettlementPaymentRequestResponse> {
    return request(
      `/api/tenants/${tenantId}/settlements/${batchId}/request-payment`,
      { method: 'POST' },
    )
  },

  bulkCreate(tenantId: string, data: BulkCreateRequest): Promise<SettlementQrResponse[]> {
    return request(`/api/tenants/${tenantId}/settlements/bulk-create`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

}
