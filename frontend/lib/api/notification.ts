// Frontend API client — one namespace per domain.
import type { NotificationResponse } from '@/components/notifications/types/notification'
import { request } from './http'
import type { PaginatedData } from './http'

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
