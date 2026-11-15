import { useState } from "react";

import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import { cn } from "@/components/parts/helpers/utils";
import { digitsOnly } from "@/components/forms/helpers/numeric-input";
import { formatVnd } from "@/lib/api";
import { lineItemSubtotal } from "@/components/cash-out/helpers/cash-out-helpers";
import type { CashOutLineItemCreate } from "@/components/cash-out/types/cash-out";
import type { LineItemFieldErrors } from "@/components/forms/line-item-types";
import type { FormTranslator } from "./form-translator";

interface LineItemHeaderFieldsProps {
  item: CashOutLineItemCreate;
  index: number;
  isFirst: boolean;
  fieldErrors?: LineItemFieldErrors;
  onUpdate: (
    index: number,
    field: keyof CashOutLineItemCreate,
    value: string | number,
  ) => void;
  t: FormTranslator;
}

/** Description, quantity, unit price, discount and amount of one line item. */
export function LineItemHeaderFields({
  item,
  index,
  isFirst,
  fieldErrors,
  onUpdate,
  t,
}: LineItemHeaderFieldsProps) {
  const [quantityDraft, setQuantityDraft] = useState(() => ({
    value: String(item.quantity),
    quantity: item.quantity,
  }));
  if (quantityDraft.quantity !== item.quantity) {
    setQuantityDraft({
      value: String(item.quantity),
      quantity: item.quantity,
    });
  }

  const lineSubtotal = lineItemSubtotal(item.quantity, item.unit_price);
  const lineDiscount = item.discount_amount ?? 0;
  const lineAmount = lineSubtotal - lineDiscount;

  return (
    <>
      <div className="space-y-1">
        {isFirst && (
          <Label htmlFor={`line-item-description-${index}`} className="text-xs text-foreground">
            {t("cashOut.form.lineItems.description")}
          </Label>
        )}
        <Input
          id={`line-item-description-${index}`}
          aria-label={t("cashOut.form.lineItems.description")}
          placeholder={t("cashOut.form.lineItems.descriptionPlaceholder")}
          value={item.description}
          onChange={(e) => onUpdate(index, "description", e.target.value)}
          className={cn(
            "bg-background",
            fieldErrors?.description &&
              "border-destructive ring-1 ring-destructive/40 focus-visible:ring-destructive",
          )}
          aria-invalid={fieldErrors?.description ? true : undefined}
        />
      </div>
      <div className="space-y-1">
        {isFirst && (
          <Label htmlFor={`line-item-quantity-${index}`} className="text-xs text-foreground">
            {t("cashOut.form.lineItems.quantity")}
          </Label>
        )}
        <Input
          id={`line-item-quantity-${index}`}
          aria-label={t("cashOut.form.lineItems.quantity")}
          type="number"
          inputMode="decimal"
          step="0.001"
          min={0.001}
          value={quantityDraft.value}
          onChange={(e) => {
            const raw = e.target.value;
            setQuantityDraft({ value: raw, quantity: item.quantity });
            const parsed = Number(raw);
            if (raw.trim() && Number.isFinite(parsed) && parsed > 0) {
              onUpdate(index, "quantity", parsed);
            }
          }}
          onBlur={() =>
            setQuantityDraft({
              value: String(item.quantity),
              quantity: item.quantity,
            })
          }
          className="bg-background"
        />
      </div>
      <div className="space-y-1">
        {isFirst && (
          <Label htmlFor={`line-item-unit-price-${index}`} className="text-xs text-foreground">
            {t("cashOut.form.lineItems.unitPrice")}
          </Label>
        )}
        <Input
          id={`line-item-unit-price-${index}`}
          aria-label={t("cashOut.form.lineItems.unitPrice")}
          type="number"
          inputMode="numeric"
          pattern="[0-9]*"
          min={0}
          step={1000}
          value={item.unit_price || ""}
          onChange={(e) =>
            onUpdate(
              index,
              "unit_price",
              parseInt(digitsOnly(e.target.value), 10) || 0,
            )
          }
          className={cn(
            "bg-background",
            fieldErrors?.unitPrice &&
              "border-destructive ring-1 ring-destructive/40 focus-visible:ring-destructive",
          )}
          aria-invalid={fieldErrors?.unitPrice ? true : undefined}
        />
      </div>
      <div className="space-y-1">
        {isFirst && (
          <Label htmlFor={`line-item-discount-${index}`} className="text-xs text-foreground">
            Discount
          </Label>
        )}
        <Input
          id={`line-item-discount-${index}`}
          aria-label="Discount"
          type="number"
          inputMode="numeric"
          pattern="[0-9]*"
          min={0}
          step={1000}
          value={item.discount_amount}
          placeholder="0"
          onChange={(e) => {
            const parsed = parseInt(digitsOnly(e.target.value), 10);
            onUpdate(index, "discount_amount", Number.isNaN(parsed) ? 0 : parsed);
          }}
          className="bg-background"
        />
      </div>
      <div className="space-y-1">
        {isFirst && (
          <Label className="text-xs text-foreground">
            {t("cashOut.form.lineItems.amount")}
          </Label>
        )}
        <div className="flex h-9 items-center text-sm font-medium text-foreground">
          {formatVnd(lineAmount)}
        </div>
        <p className="text-xs text-muted-foreground">
          Subtotal {formatVnd(lineSubtotal)}
        </p>
      </div>
    </>
  );
}
