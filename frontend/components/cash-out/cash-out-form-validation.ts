import {
  buildLineItemSubmission,
  getLineItemValidationError,
} from "@/components/cash-out/helpers/cash-out-helpers";
import type { CashOutLineItemCreate } from "@/components/cash-out/types/cash-out";
import type { LineItemFieldErrors } from "@/components/LineItemsForm";

/** The result of checking the form's line items. */
export interface LineItemValidation {
  /** Per-index field errors, for the inputs to render. */
  errors: Record<number, LineItemFieldErrors>;
  /** Per-index message from the shared validator. */
  messages: Record<number, string>;
  /** The index of the first line item that failed, for scrolling to it. */
  firstErroringIndex: number | null;
  /** The line items that passed validation, normalized for the API. */
  validItems: CashOutLineItemCreate[];
  /** Whether at least one line item is valid. */
  hasAnyValidLine: boolean;
}

function validateLineItem(item: CashOutLineItemCreate): {
  fieldErrors: LineItemFieldErrors;
  message: string | null;
} {
  const fieldErrors: LineItemFieldErrors = {};
  if (!item.description.trim()) {
    fieldErrors.description = true;
  }
  if (item.unit_price <= 0 || item.quantity <= 0) {
    fieldErrors.unitPrice = true;
  }
  if (item.participant_ids.length === 0) {
    fieldErrors.participants = true;
  }
  const builtItem = buildLineItemSubmission(item);
  const message = getLineItemValidationError(builtItem);
  return { fieldErrors, message };
}

function isValidLineItem(item: CashOutLineItemCreate): boolean {
  return Boolean(
    item.description.trim() &&
      item.unit_price > 0 &&
      item.participant_ids.length > 0
  );
}

/**
 * Validate every line item of the cash-out form.
 *
 * Returns the per-field errors to render, the per-item validator messages,
 * the first failing index (so the form can scroll to it) and the normalized
 * items that are ready to submit.
 */
export function validateLineItems(
  lineItems: CashOutLineItemCreate[]
): LineItemValidation {
  const errors: Record<number, LineItemFieldErrors> = {};
  const messages: Record<number, string> = {};
  let firstErroringIndex: number | null = null;

  lineItems.forEach((item, index) => {
    const { fieldErrors, message } = validateLineItem(item);
    const hasFieldError = Object.values(fieldErrors).some(Boolean);
    if (!hasFieldError && !message) {
      return;
    }
    errors[index] = fieldErrors;
    if (message) {
      messages[index] = message;
    }
    if (firstErroringIndex === null) {
      firstErroringIndex = index;
    }
  });

  const validItems = lineItems
    .map(buildLineItemSubmission)
    .filter(
      (item) =>
        item.description && item.unit_price > 0 && item.participant_ids.length > 0
    );

  return {
    errors,
    messages,
    firstErroringIndex,
    validItems,
    hasAnyValidLine: lineItems.some(isValidLineItem),
  };
}

/** The discount cannot be negative, cannot exceed the total, and cannot zero it out. */
export function validateDiscount(
  discountAmount: number,
  total: number,
  totalMustBePositiveMessage: string
): string | null {
  if (discountAmount < 0) {
    return "Cash-out discount cannot be negative";
  }
  if (discountAmount > total) {
    return "Cash-out discount cannot exceed remaining line total";
  }
  if (total - discountAmount <= 0) {
    return totalMustBePositiveMessage;
  }
  return null;
}
