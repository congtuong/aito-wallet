import { Card, CardContent, CardHeader, CardTitle } from "@/components/cash-out/ui/card";
import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";
import { MemberSelector } from "@/components/MemberSelector";
import { digitsOnly } from "@/components/forms/helpers/numeric-input";
import { cn } from "@/components/parts/helpers/utils";
import type React from "react";
import type { CashOutCategory } from "@/lib/types/enums";
import type { MemberResponse } from "@/components/members/types/member";
import type { FormTranslator } from "@/components/forms/parts/form-translator";

const CATEGORIES: CashOutCategory[] = [
  "booking",
  "ministop",
  "coaching",
  "equipment",
  "other",
];

interface CashOutBasicInfoCardProps {
  tenantId: string;
  title: string;
  category: CashOutCategory;
  paidById: string;
  paidByError: string | null;
  discountAmount: number;
  discountError: string | null;
  remainingAfterDiscount: number;
  paidByRef: React.RefObject<HTMLDivElement | null>;
  discountRef: React.RefObject<HTMLDivElement | null>;
  members: MemberResponse[];
  onTitleChange: (value: string) => void;
  onCategoryChange: (value: CashOutCategory) => void;
  onPaidByChange: (value: string) => void;
  onDiscountAmountChange: (value: number) => void;
  t: FormTranslator;
}

/** Basic info card — title, category, payer and cash-out discount. */
export function CashOutBasicInfoCard({
  tenantId,
  title,
  category,
  paidById,
  paidByError,
  discountAmount,
  discountError,
  remainingAfterDiscount,
  paidByRef,
  discountRef,
  members,
  onTitleChange,
  onCategoryChange,
  onPaidByChange,
  onDiscountAmountChange,
  t,
}: CashOutBasicInfoCardProps) {
  return (
    <Card className="bg-card">
      <CardHeader>
        <CardTitle className="text-foreground">{t("cashOut.form.basicInfo")}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="title" className="text-foreground">{t("cashOut.form.title")}</Label>
          <Input
            id="title"
            placeholder={t("cashOut.form.titlePlaceholder")}
            value={title}
            onChange={(e) => onTitleChange(e.target.value)}
            className="bg-background"
          />
        </div>

        <div className="space-y-2">
          <Label htmlFor="category" className="text-foreground">{t("cashOut.form.category")} *</Label>
          <Select
            value={category}
            onValueChange={(v) => onCategoryChange(v as CashOutCategory)}
          >
            <SelectTrigger id="category" className="bg-background">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {CATEGORIES.map((cat) => (
                <SelectItem key={cat} value={cat}>
                  {t(`cashOut.category.${cat}`)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div ref={paidByRef}>
          <MemberSelector
            tenantId={tenantId}
            value={paidById}
            onChange={onPaidByChange}
            label={t("cashOut.form.paidBy") + " *"}
            error={paidByError ?? undefined}
            members={members}
          />
        </div>

        <div ref={discountRef} className="space-y-2">
          <Label htmlFor="discount_amount" className="text-foreground">Cash-out discount</Label>
          <Input
            id="discount_amount"
            type="number"
            inputMode="numeric"
            pattern="[0-9]*"
            min={0}
            step={1000}
            value={discountAmount}
            placeholder="0"
            onChange={(e) => {
              const parsed = parseInt(digitsOnly(e.target.value), 10);
              onDiscountAmountChange(Number.isNaN(parsed) ? 0 : parsed);
            }}
            className={cn(
              "bg-background",
              discountError && "border-destructive ring-1 ring-destructive/40 focus-visible:ring-destructive"
            )}
            aria-invalid={discountError ? true : undefined}
          />
          <p className="text-xs text-muted-foreground">
            Remaining after line discounts: {remainingAfterDiscount}
          </p>
          {discountError && (
            <p className="text-xs font-medium text-destructive" role="alert">
              {discountError}
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
