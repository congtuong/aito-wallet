import { calculateLineItemsTotal } from "@/components/cash-out/helpers/cash-out-helpers";
import type { CashOutCategory } from "@/lib/types/enums";
import type {
  CashOutCreate,
  CashOutLineItemCreate,
  CashOutUpdate,
} from "@/components/cash-out/types/cash-out";
import type { LineItemFieldErrors } from "@/components/LineItemsForm";
import { validateDiscount, validateLineItems } from "../cash-out-form-validation";

/** Everything the cash-out form validates before submitting. */
export interface CashOutFormValidation {
  paidByError: string | null;
  discountError: string | null;
  lineItemErrors: Record<number, LineItemFieldErrors>;
  lineItemMessages: Record<number, string>;
  hasAnyValidLine: boolean;
  hasLineErrors: boolean;
  firstErroringLineIndex: number | null;
  normalizedLineItems: CashOutLineItemCreate[];
  total: number;
}

/** Validates the payer, the line items and the discount of the form. */
export function validateCashOutForm(params: {
  paidById: string;
  discountAmount: number;
  lineItems: CashOutLineItemCreate[];
  fillRequiredMessage: string;
  totalMustBePositiveMessage: string;
}): CashOutFormValidation {
  const { paidById, discountAmount, lineItems } = params;
  const paidByError: string | null = !paidById
    ? params.fillRequiredMessage
    : null;
  const lineItemValidation = validateLineItems(lineItems);
  const total = calculateLineItemsTotal(lineItems);
  const discountError = validateDiscount(
    discountAmount,
    total,
    params.totalMustBePositiveMessage,
  );

  return {
    paidByError,
    discountError,
    lineItemErrors: lineItemValidation.errors,
    lineItemMessages: lineItemValidation.messages,
    hasAnyValidLine: lineItemValidation.hasAnyValidLine,
    hasLineErrors: Object.keys(lineItemValidation.errors).length > 0,
    firstErroringLineIndex: lineItemValidation.firstErroringIndex,
    normalizedLineItems: lineItemValidation.validItems,
    total,
  };
}

/** Builds the API payload of a valid cash-out form. */
export function buildCashOutPayload(params: {
  paidById: string;
  title: string;
  category: CashOutCategory;
  discountAmount: number;
  notes: string;
  normalizedLineItems: CashOutLineItemCreate[];
}): CashOutCreate | CashOutUpdate {
  const effectiveTitle =
    params.title ||
    params.normalizedLineItems[0]?.description ||
    "Untitled";

  return {
    paid_by: params.paidById,
    title: effectiveTitle,
    category: params.category,
    discount_amount: params.discountAmount,
    line_items: params.normalizedLineItems,
    notes: params.notes || null,
  };
}
