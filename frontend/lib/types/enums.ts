// Frontend API types — canonical mirror of the backend schemas.

// --- Enums ---
export type CashOutCategory =
  | 'booking'
  | 'ministop'
  | 'coaching'
  | 'equipment'
  | 'other'

export type CashOutStatus = 'pending_approval' | 'open' | 'closed' | 'cancelled'

export type MemberRole = 'owner' | 'admin' | 'member' | 'guest'
