import type { MemberResponse } from "@/components/members/types/member";
import type { NetDebtPair } from "@/components/members/types/settlement";

/**
 * Canonical signed position for a member.
 *
 * Backend `credit` is already `max(incoming remaining - outgoing remaining +
 * topups, 0)`, and `remaining_debt` is the outgoing remaining. The two are not
 * independent buckets: adding them would double-charge the outgoing side.
 */
export function memberNetPosition(
  member: Pick<MemberResponse, "credit" | "remaining_debt">,
): number {
  if ((member.credit ?? 0) > 0) return member.credit;
  return -(member.remaining_debt ?? 0);
}

/** Same signed position from the shared portal's pairwise net debts. */
export function netPositionFromDebtPairs(
  pairs: NetDebtPair[],
  memberId: string,
): number {
  const incoming = pairs
    .filter((pair) => pair.to_member_id === memberId)
    .reduce((total, pair) => total + pair.net_amount, 0);
  const outgoing = pairs
    .filter((pair) => pair.from_member_id === memberId)
    .reduce((total, pair) => total + pair.net_amount, 0);
  return incoming - outgoing;
}
