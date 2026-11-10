// Frontend API types — canonical mirror of the backend schemas.

// --- Members ---
export interface MemberCreate {
  name: string
  /** One of phone/email is required. Phone is the primary identifier
   *  (E.164); email is the alternate for phone-less ghosts. */
  phone?: string
  email?: string
  role?: string
}

export interface MemberUpdate {
  name?: string
  phone?: string
  email?: string
  role?: string
}

/** The response of creating a member. `pin` carries the plaintext PIN
 *  once, for a member created without an account — it is the only time
 *  the plaintext exists. Null when the member was linked to an account
 *  and authenticates with a password instead. */
export interface MemberCreateResponse extends MemberResponse {
  pin?: string | null
}

export interface MemberMeResponse {
  id: string
  tenant_id: string
  user_id: string | null
  name: string
  email?: string | null
  phone?: string | null
  role: string
  pin_hash?: string | null
}

export interface MemberResponse {
  id: string
  tenant_id: string
  /** Null for ghost rows (``user_id IS NULL``). Set once a real user
   *  registers with a matching phone and the row is linked. */
  user_id: string | null
  name: string
  phone?: string | null
  email?: string | null
  balance: number
  remaining_debt: number
  credit: number
  role: string
  joined_at: string
  /** ISO timestamp if the member has been soft-archived. */
  archived_at?: string | null
  /** Optional reason captured at archive time. */
  archived_reason?: string | null
  /** Marker — non-null when the member has a PIN configured (ghost or
   *  real-user alternate auth). Never contains the plaintext hash. */
  pin_hash?: string | null
}
