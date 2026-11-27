// Frontend API client — one namespace per domain.
import type { BankTransferQRRequest, BankTransferQRResponse, PaymentCreate, PaymentResponse } from '@/components/transactions/types/payment'
import { newIdempotencyKey, request } from './http'
import type { PaginatedData } from './http'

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

  create(
    tenantId: string,
    data: PaymentCreate,
    idempotencyKey?: string,
  ): Promise<PaymentResponse> {
    return request(`/api/tenants/${tenantId}/payments`, {
      method: 'POST',
      // A retry must reuse the caller's key, or cash is recorded twice.
      headers: { 'Idempotency-Key': idempotencyKey ?? newIdempotencyKey() },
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
