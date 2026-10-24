import type { CashOutLineItemCreate, SplitType } from "@/components/cash-out/types/cash-out";

/** Replaces a single field of the line item at `index`. */
export function updateLineItem(
  items: CashOutLineItemCreate[],
  index: number,
  field: keyof CashOutLineItemCreate,
  value: string | number,
): CashOutLineItemCreate[] {
  return items.map((item, i) =>
    i === index ? { ...item, [field]: value } : item,
  );
}

/** Writes a custom-amount or percentage split value for one member. */
export function updateLineItemSplitValue(
  items: CashOutLineItemCreate[],
  index: number,
  splitField: "custom_amounts" | "percentages",
  memberId: string,
  value: number,
): CashOutLineItemCreate[] {
  return items.map((item, itemIndex) => {
    if (itemIndex !== index) {
      return item;
    }

    return {
      ...item,
      [splitField]: {
        ...(item[splitField] ?? {}),
        [memberId]: value,
      },
    };
  });
}

/** Switches the split mode and clears the split maps that no longer apply. */
export function updateLineItemSplitType(
  items: CashOutLineItemCreate[],
  index: number,
  splitType: SplitType,
): CashOutLineItemCreate[] {
  return items.map((item, itemIndex) => {
    if (itemIndex !== index) {
      return item;
    }

    return {
      ...item,
      split_type: splitType,
      ...(splitType !== "custom" ? { custom_amounts: undefined } : {}),
      ...(splitType !== "percentage" ? { percentages: undefined } : {}),
    };
  });
}

/** Adds or removes a participant from the line item at `index`. */
export function toggleLineItemParticipant(
  items: CashOutLineItemCreate[],
  index: number,
  memberId: string,
): CashOutLineItemCreate[] {
  return items.map((item, itemIndex) => {
    if (itemIndex !== index) {
      return item;
    }

    const participant_ids = item.participant_ids.includes(memberId)
      ? item.participant_ids.filter((id) => id !== memberId)
      : [...item.participant_ids, memberId];

    return { ...item, participant_ids };
  });
}
