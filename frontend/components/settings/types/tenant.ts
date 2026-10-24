// Frontend API types — canonical mirror of the backend schemas.

// --- Tenants ---
export interface TenantCreate {
  name: string
  pin?: string
}

export interface TenantUpdate {
  name?: string
}

export interface TenantResponse {
  id: string
  name: string
  invite_code: string
  has_pin: boolean
  created_at: string
}

/** Shape returned by `GET /api/tenants`. `invite_code` is intentionally
 * omitted — fetch single tenant for it. */
export interface TenantListResponse {
  id: string
  name: string
  has_pin: boolean
  created_at: string
}
