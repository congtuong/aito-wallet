// Frontend API client — one namespace per domain.
import type { NoteCreate, NoteResponse } from '@/components/cash-out/types/note'
import { request } from './http'
import type { PaginatedData } from './http'

// --- Cash Out Notes ---
export const noteApi = {
  list(tenantId: string, cashOutId: string, page: number = 1, page_size: number = 20): Promise<PaginatedData<NoteResponse>> {
    return request(`/api/tenants/${tenantId}/cash-outs/${cashOutId}/notes?page=${page}&page_size=${page_size}`)
  },

  create(tenantId: string, cashOutId: string, authorMemberId: string, data: NoteCreate): Promise<NoteResponse> {
    return request(`/api/tenants/${tenantId}/cash-outs/${cashOutId}/notes`, {
      method: 'POST',
      body: JSON.stringify(data),
    })
  },

  delete(tenantId: string, cashOutId: string, noteId: string, requesterMemberId: string): Promise<void> {
    return request(`/api/tenants/${tenantId}/cash-outs/${cashOutId}/notes/${noteId}`, {
      method: 'DELETE',
    })
  },
}
