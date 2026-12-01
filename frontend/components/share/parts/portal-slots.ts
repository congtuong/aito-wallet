import type { MemberSlotSummary } from "@/components/cash-out/helpers/cash-out-helpers";

export type SlotTranslate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

/**
 * Slot totals can span several line items. A bare multiplier next to a
 * weighted amount reads like "pay twice", so always name the unit and, for
 * multiple lines, say across how many items the slots are spread.
 */
export function memberShareWithSlots(
  summary: MemberSlotSummary,
  t: SlotTranslate,
): string {
  if (summary.lines > 1) {
    return t("share.portal.yourShareSlotsAcross", {
      count: summary.slots,
      items: summary.lines,
    });
  }
  return t("share.portal.yourShareSlots", { count: summary.slots });
}

export function memberSlotsHeld(
  summary: MemberSlotSummary,
  t: SlotTranslate,
): string {
  if (summary.lines > 1) {
    return t("share.portal.slotsHeldAcross", {
      count: summary.slots,
      items: summary.lines,
    });
  }
  return t("share.portal.slotsHeld", { count: summary.slots });
}
