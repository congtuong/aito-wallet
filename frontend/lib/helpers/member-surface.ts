import { isStaffRole } from "@/lib/helpers/roles";

/**
 * Where a non-staff member belongs when the management shell is not theirs.
 *
 * `/finance` is a real member surface (their debts, QR requests, receipts), so
 * it opens the portal's settle view instead of dropping them on the invite
 * landing. `null` means "leave the route alone": staff keep the management
 * shell, and Telegram linking stays reachable during onboarding.
 */
export function memberSurfaceRedirectPath(
  tenantId: string,
  pathname: string,
  role: string | null,
  settled: boolean,
): string | null {
  if (!settled || !role || isStaffRole(role)) return null;
  if (/^\/t\/[^/]+\/telegram-link\/?$/.test(pathname)) return null;
  if (/^\/t\/[^/]+\/finance\/?$/.test(pathname)) {
    return `/t/${tenantId}/share/settle`;
  }
  return `/t/${tenantId}/share`;
}
