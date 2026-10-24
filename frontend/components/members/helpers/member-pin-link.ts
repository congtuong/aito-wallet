/**
 * Guest (PIN) sign-in links.
 *
 * The admin-facing share link (`/t/{tenantId}/share?share_token=…`) lets
 * a visitor join the group. A member who already exists signs in with a
 * PIN instead, on `/t/{tenantId}/share/pin` — the same link plus the
 * member id so the PIN page can pre-fill the member field.
 *
 * Kept as a pure function so the URL shape is unit-testable without a
 * browser.
 */

export interface MemberPinLinkParams {
  /** Origin the link is served from, e.g. `https://courtpay.app`. */
  origin: string
  /** Tenant the member belongs to. */
  tenantId: string
  /** Tenant share token — the public door of the tenant. */
  shareToken: string
  /** Member id the guest signs in as. */
  memberId: string
}

/**
 * Build the per-member PIN sign-in link:
 * `${origin}/t/${tenantId}/share/pin?share_token=…&member_id=…`
 */
export function buildMemberPinLink({
  origin,
  tenantId,
  shareToken,
  memberId,
}: MemberPinLinkParams): string {
  const query = new URLSearchParams({
    share_token: shareToken,
    member_id: memberId,
  });
  const base = origin.replace(/\/+$/, "");
  return `${base}/t/${tenantId}/share/pin?${query.toString()}`;
}
