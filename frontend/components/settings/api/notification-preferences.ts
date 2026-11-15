// Frontend API client — the signed-in user's notification channels.
import { request } from '@/lib/api/http'
import type {
  NotificationPreferences,
  NotificationPreferencesUpdate,
} from '@/components/settings/types/notification-preferences'

export const notificationPreferencesApi = {
  get(): Promise<NotificationPreferences> {
    return request<NotificationPreferences>('/api/auth/me/notification-preferences')
  },

  update(data: NotificationPreferencesUpdate): Promise<NotificationPreferences> {
    return request<NotificationPreferences>('/api/auth/me/notification-preferences', {
      method: 'PATCH',
      body: JSON.stringify(data),
    })
  },
}
