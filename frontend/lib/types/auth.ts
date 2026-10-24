// Frontend API types — canonical mirror of the backend schemas.

// TypeScript types matching the backend API schemas.
// These are the canonical frontend types — all components import from here.
// --- Auth ---
export interface SendCodeRequest {
  email: string
  name: string
}

export interface VerifyCodeRequest {
  email: string
  code: string
  password: string
  /** Mirror of ``password`` — backend rejects mismatch with 422. */
  confirm_password: string
  name: string
  // Atomic register+join: when present, the backend attaches the new
  // user to the share-tenant in the same transaction. ``tenant_id`` +
  // ``share_token`` together gate the join; ``pin`` is required only
  // when the tenant has an invite PIN set.
  share_token?: string
  tenant_id?: string
  pin?: string
  // Optional E.164 phone. Required for the share-context register path
  // to trigger the ghost-row phone-match merge: the new user inherits
  // the share tenant's matching ghost row, which carries the
  // member-side balance/debt history.
  phone?: string
}

export interface ResendCodeRequest {
  email: string
}

export interface EmailDispatchResponse {
  email_sent: boolean
}

export interface LoginRequest {
  email: string
  password: string
}

export interface AuthResponse {
  access_token: string
  refresh_token: string
  user_id: string
  name: string
  email: string
  // Populated only on register+join — lets the frontend route straight
  // to /t/<tenantId>/dashboard without a follow-up /me call.
  tenant_id?: string | null
  member_id?: string | null
}

export interface ResetPasswordRequest {
  token: string
  new_password: string
}

export interface UserResponse {
  id: string
  email: string
  name: string
  phone?: string | null
  created_at: string
  /** True once the user has completed email verification. */
  email_verified: boolean
  /**
   * True for a guest (PIN-only) member — the session is described by the
   * tenant member row, so there is no `users` row behind it.
   */
  is_ghost?: boolean
  /** Tenant member id — the `id` of a guest session. */
  member_id?: string
  /** Tenant the member belongs to. */
  tenant_id?: string
  /** Member role inside the tenant (`admin`, `owner`, `member`, …). */
  role?: string
}
