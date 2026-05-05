/**
 * Storage utilities for persistent client-side state
 */

export const STORAGE_KEYS = {
  LAST_TENANT_ID: 'courtpay_last_tenant_id',
} as const;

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
