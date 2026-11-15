// Frontend API types — canonical mirror of the backend schemas.

export interface NotificationPreferences {
  in_app: boolean
  telegram: boolean
  email: boolean
  telegram_linked: boolean
  telegram_available: boolean
  email_available: boolean
}

export interface NotificationPreferencesUpdate {
  telegram?: boolean
  email?: boolean
}
