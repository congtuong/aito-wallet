// Frontend API types — canonical mirror of the backend schemas.

// --- AI Settings ---
export type AIProvider = 'gemini' | 'openai' | 'anthropic' | 'openrouter'

export interface AISettings {
  provider: AIProvider
  api_key?: string | null
  has_custom_key: boolean
}

export interface AISettingsUpdate {
  provider: AIProvider
  api_key?: string
}
