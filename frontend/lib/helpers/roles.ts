/** Roles that may use the management app. Everyone else uses the member portal. */
export const STAFF_ROLES = new Set(["owner", "admin", "tenant_admin"]);

export function isStaffRole(role: string | null | undefined): boolean {
  return Boolean(role && STAFF_ROLES.has(role));
}
