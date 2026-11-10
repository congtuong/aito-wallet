/**
 * Storage utilities for persistent client-side state
 */

export const STORAGE_KEYS = {
  LAST_TENANT_ID: 'courtpay_last_tenant_id',
  /** An account that exists but has not confirmed its email yet. Holds
   *  the password the person just typed, so the verification step can
   *  claim the row without asking for it a second time. Session storage:
   *  it must not outlive the tab. */
  PENDING_VERIFICATION: 'courtpay_pending_verification',
  /** The member who just signed in with a PIN and is on their way to
   *  creating an account. Holds the phone the new account must carry so
   *  the backend can link the ghost row to it. */
  PENDING_CLAIM: 'courtpay_pending_claim',
} as const;

/**
 * A member awaiting account creation.
 *
 * The phone is the identifier: the backend links a ghost row to the new
 * account by matching it, so it must travel from the PIN page to the
 * registration form intact. It is kept in local storage rather than the
 * URL — a phone number in the address bar leaks into browser history and
 * into anything that logs the URL.
 */
export interface PendingClaim {
  /** The phone the member signed in with. Null when the member row has
   *  no phone on file — there is nothing to link the account by. */
  phone: string | null;
  /** The member's name — prefills the registration form. */
  name: string | null;
  /** The tenant the claim belongs to. A claim from another group is
   *  ignored — the phone must not leak into an unrelated signup. */
  tenantId: string | null;
  /** When the claim was written. A claim older than the TTL is dropped:
   *  a sign-in that was abandoned must not prefill a later signup. */
  savedAt: number;
}

/** How long a pending claim stays valid. Long enough to walk through
 *  the sign-up (email code included), short enough that an abandoned
 *  sign-in does not haunt the next one. */
export const PENDING_CLAIM_TTL_MS = 60 * 60 * 1000;

/**
 * Saves the last active tenant ID to local storage
 */
export function saveLastTenantId(tenantId: string): void {
  if (typeof window === 'undefined') return;
  localStorage.setItem(STORAGE_KEYS.LAST_TENANT_ID, tenantId);
}

/**
 * Retrieves the last active tenant ID from local storage
 */
export function getLastTenantId(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(STORAGE_KEYS.LAST_TENANT_ID);
}

/**
 * Clears the last active tenant ID from local storage
 */
export function clearLastTenantId(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(STORAGE_KEYS.LAST_TENANT_ID);
}

/**
 * Stores the member awaiting account creation.
 */
export function savePendingClaim(claim: Omit<PendingClaim, "savedAt">): void {
  if (typeof window === 'undefined') return;
  localStorage.setItem(
    STORAGE_KEYS.PENDING_CLAIM,
    JSON.stringify({ ...claim, savedAt: Date.now() }),
  );
}

/**
 * Reads the member awaiting account creation, or null when there is none.
 */
export function getPendingClaim(): PendingClaim | null {
  if (typeof window === 'undefined') return null;
  const raw = localStorage.getItem(STORAGE_KEYS.PENDING_CLAIM);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Partial<PendingClaim>;
    if (
      typeof parsed.savedAt !== "number" ||
      Date.now() - parsed.savedAt > PENDING_CLAIM_TTL_MS
    ) {
      // Expired — an abandoned sign-in must not prefill a later signup.
      clearPendingClaim();
      return null;
    }
    return {
      phone: parsed.phone ?? null,
      name: parsed.name ?? null,
      tenantId: parsed.tenantId ?? null,
      savedAt: parsed.savedAt,
    };
  } catch {
    // A corrupt entry must not break the registration page.
    clearPendingClaim();
    return null;
  }
}

/**
 * Clears the pending account-creation claim.
 */
export function clearPendingClaim(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(STORAGE_KEYS.PENDING_CLAIM);
}

/**
 * An account waiting for its email confirmation.
 *
 * Login refuses an unverified account (403 `email_not_verified`) and
 * forwards the person to `/verify-email`. The password travels with the
 * handoff because claiming the code writes the real hash — without it the
 * account would be confirmed with no password at all.
 */
export interface PendingVerification {
  email: string;
  password: string;
  savedAt: number;
}

/** Matches the verification-code lifetime. */
export const PENDING_VERIFICATION_TTL_MS = 15 * 60 * 1000;

export function savePendingVerification(
  pending: Omit<PendingVerification, "savedAt">,
): void {
  if (typeof window === "undefined") return;
  window.sessionStorage.setItem(
    STORAGE_KEYS.PENDING_VERIFICATION,
    JSON.stringify({ ...pending, savedAt: Date.now() }),
  );
}

/** The pending verification for *email*, or null when absent/expired. */
export function getPendingVerification(
  email?: string | null,
): PendingVerification | null {
  if (typeof window === "undefined") return null;
  const raw = window.sessionStorage.getItem(STORAGE_KEYS.PENDING_VERIFICATION);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Partial<PendingVerification>;
    const savedAt = parsed.savedAt;
    const expired =
      typeof savedAt !== "number" ||
      Date.now() - savedAt > PENDING_VERIFICATION_TTL_MS;
    const wrongAccount =
      !!email && parsed.email?.toLowerCase() !== email.toLowerCase();
    if (expired || wrongAccount || !parsed.email || !parsed.password) {
      clearPendingVerification();
      return null;
    }
    return { email: parsed.email, password: parsed.password, savedAt };
  } catch {
    clearPendingVerification();
    return null;
  }
}

export function clearPendingVerification(): void {
  if (typeof window === "undefined") return;
  window.sessionStorage.removeItem(STORAGE_KEYS.PENDING_VERIFICATION);
}
