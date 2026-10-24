import type React from "react";

/**
 * Scrolls the form to the field that failed validation, in the same order the
 * fields are rendered: payer, first invalid line item, then discount.
 */
export function scrollToCashOutFormError(params: {
  paidByError: string | null;
  paidByRef: React.RefObject<HTMLDivElement | null>;
  firstErroringLineIndex: number | null;
  lineItemsRef: React.RefObject<HTMLDivElement | null>;
  discountError: string | null;
  discountRef: React.RefObject<HTMLDivElement | null>;
}) {
  const {
    paidByError,
    paidByRef,
    firstErroringLineIndex,
    lineItemsRef,
    discountError,
    discountRef,
  } = params;

  if (paidByError && paidByRef.current) {
    paidByRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }
  if (firstErroringLineIndex !== null && lineItemsRef.current) {
    const cards = lineItemsRef.current.querySelectorAll(
      "[data-line-item-card]"
    );
    const card = cards[firstErroringLineIndex] as HTMLElement | undefined;
    card?.scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }
  if (discountError && discountRef.current) {
    discountRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
  }
}
