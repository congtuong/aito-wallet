// Frontend API client — one namespace per domain.
import type { WebhookSecretResponse } from '@/lib/types/webhook-secret'
import { request } from '@/lib/api/http'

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
