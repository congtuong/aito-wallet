// Frontend API types — canonical mirror of the backend schemas.

// --- Telegram ---
export interface TelegramLinkTokenResponse {
  token: string
  bot_username: string
}

export interface TelegramStatusResponse {
  is_linked: boolean
  telegram_user_id?: string | null
  telegram_chat_id?: string | null
}
