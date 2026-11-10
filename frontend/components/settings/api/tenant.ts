// Frontend API client — one namespace per domain.
import type { TenantCreate, TenantListResponse, TenantResponse, TenantUpdate } from '@/components/settings/types/tenant'
import { request } from '@/lib/api/http'

// Tenant metadata changes rarely, and several shells ask for it on every
// navigation. Keep a short-lived in-memory cache so revisiting a page does
// not pay for the same GET again. Mutations below invalidate it.
const TENANT_CACHE_TTL_MS = 30_000;
const tenantCache = new Map<string, { value: unknown; expires: number }>();

function cachedTenant<T>(key: string, load: () => Promise<T>): Promise<T> {
  const hit = tenantCache.get(key) as { value: T; expires: number } | undefined;
  if (hit && hit.expires > Date.now()) return Promise.resolve(hit.value);
  return load().then((value) => {
    tenantCache.set(key, { value, expires: Date.now() + TENANT_CACHE_TTL_MS });
    return value;
  });
}

function invalidateTenants(id?: string): void {
  tenantCache.delete('tenant-list');
  if (id) tenantCache.delete(`tenant:${id}`);
}

// --- Tenants ---
export const tenantApi = {
  create(data: TenantCreate): Promise<TenantResponse> {
    return request<TenantResponse>('/api/tenants', {
      method: 'POST',
      body: JSON.stringify(data),
    }).then((tenant) => {
      invalidateTenants(tenant.id);
      return tenant;
    })
  },

  list(): Promise<TenantListResponse[]> {
    return cachedTenant<TenantListResponse[]>('tenant-list', () =>
      request<TenantListResponse[]>('/api/tenants'),
    )
  },

  get(id: string): Promise<TenantResponse> {
    return cachedTenant<TenantResponse>(`tenant:${id}`, () =>
      request<TenantResponse>(`/api/tenants/${id}`),
    )
  },

  update(id: string, data: TenantUpdate): Promise<TenantResponse> {
    return request<TenantResponse>(`/api/tenants/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }).then((tenant) => {
      invalidateTenants(id);
      return tenant
    })
  },

  delete(id: string): Promise<void> {
    return request(`/api/tenants/${id}`, { method: 'DELETE' }).then(() => {
      invalidateTenants(id)
    })
  },

  leave(id: string): Promise<void> {
    return request(`/api/tenants/${id}/leave`, { method: 'DELETE' }).then(() => {
      invalidateTenants(id)
    })
  },

  /** Join a group with the share token from its link.
   *
   *  For someone who already has an account: the register endpoint
   *  cannot join them — it creates the account, and theirs exists. This
   *  is the join that does not create anything.
   */
  join(data: {
    /** Share-link path: both ids travel together. */
    share_token?: string;
    tenant_id?: string;
    /** Invite-code path, for groups whose admin sent a short code. */
    invite_code?: string;
    pin?: string;
  }): Promise<TenantResponse> {
    return request<TenantResponse>('/api/tenants/join', {
      method: 'POST',
      body: JSON.stringify(data),
    }).then((tenant) => {
      invalidateTenants(tenant.id);
      return tenant;
    })
  },

  setPin(id: string, pin: string): Promise<TenantResponse> {
    return request<TenantResponse>(`/api/tenants/${id}/pin`, {
      method: 'POST',
      body: JSON.stringify({ pin }),
    }).then((tenant) => {
      invalidateTenants(id);
      return tenant;
    })
  },

  removePin(id: string): Promise<TenantResponse> {
    return request<TenantResponse>(`/api/tenants/${id}/pin`, {
      method: 'DELETE',
    }).then((tenant) => {
      invalidateTenants(id);
      return tenant;
    })
  },
}
