// Frontend API client — one namespace per domain.
import type { AIProvider, AISettings, AISettingsUpdate } from '@/components/settings/types/ai-settings'
import { agentsRequest } from '@/lib/api/http'

// --- AI Settings ---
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
