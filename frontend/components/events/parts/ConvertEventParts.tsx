"use client";

import { Loader2 } from "lucide-react";
import {
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { Button } from "@/components/members/ui/button";
import { Label } from "@/components/settings/ui/label";
import { Input } from "@/components/settings/ui/input";
import { Textarea } from "@/components/events/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";
import { AmountInput } from "@/components/forms/AmountInput";
import { SplitEditor, type SplitMember } from "@/components/forms/SplitEditor";
import type { EventSplitType } from "@/components/events/types/event";
import type { CashOutCategory } from "@/lib/types/enums";

type Translate = (
  key: string,
  vars?: Record<string, string | number>,
) => string;

export const CONVERT_CATEGORIES: CashOutCategory[] = [
  "booking",
  "ministop",
  "coaching",
  "equipment",
  "other",
];

interface ConvertEventHeaderProps {
  t: Translate;
  voterCount: number;
}

export function ConvertEventHeader({ t, voterCount }: ConvertEventHeaderProps) {
  return (
    <DialogHeader>
      <DialogTitle className="text-lg font-semibold">
        {t("events.convert.title")}
      </DialogTitle>
      <p className="text-sm text-muted-foreground">
        {t("events.convert.subtitle", { count: voterCount })}
      </p>
    </DialogHeader>
  );
}

interface ConvertTotalAmountFieldProps {
  t: Translate;
  value: number;
  onChange: (value: number) => void;
}

export function ConvertTotalAmountField({
  t,
  value,
  onChange,
}: ConvertTotalAmountFieldProps) {
  return (
    <div className="space-y-2">
      <Label htmlFor="total_amount">
        {t("events.convert.totalAmount")} *
      </Label>
      <AmountInput
        id="total_amount"
        value={value}
        onChange={onChange}
        className="w-full"
      />
    </div>
  );
}

interface ConvertSplitTypeFieldProps {
  t: Translate;
  value: EventSplitType;
  onChange: (value: EventSplitType) => void;
}

export function ConvertSplitTypeField({
  t,
  value,
  onChange,
}: ConvertSplitTypeFieldProps) {
  return (
    <div className="space-y-2">
      <Label htmlFor="split_type">{t("events.convert.splitType")}</Label>
      <Select value={value} onValueChange={(v) => onChange(v as EventSplitType)}>
        <SelectTrigger id="split_type" className="bg-background">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="equal">
            {t("events.convert.equal")}
          </SelectItem>
          <SelectItem value="custom">
            {t("events.convert.custom")}
          </SelectItem>
          <SelectItem value="percentage">
            {t("events.convert.percentage")}
          </SelectItem>
          <SelectItem value="host_pays_all">
            {t("events.convert.hostPaysAll")}
          </SelectItem>
        </SelectContent>
      </Select>
    </div>
  );
}

interface ConvertSplitEditorProps {
  splitType: EventSplitType;
  splitMembers: SplitMember[];
  splits: Record<string, number>;
  percentages: Record<string, number>;
  totalAmount: number;
  onSplitsChange: (splits: Record<string, number>) => void;
  onPercentagesChange: (percentages: Record<string, number>) => void;
}

export function ConvertSplitEditor({
  splitType,
  splitMembers,
  splits,
  percentages,
  totalAmount,
  onSplitsChange,
  onPercentagesChange,
}: ConvertSplitEditorProps) {
  if (splitType === "custom") {
    return (
      <SplitEditor
        members={splitMembers}
        mode="exact"
        splits={splits}
        amount={totalAmount}
        onChange={onSplitsChange}
      />
    );
  }
  if (splitType === "equal") {
    return (
      <SplitEditor
        members={splitMembers}
        mode="equal"
        splits={splits}
        amount={totalAmount}
        onChange={onSplitsChange}
      />
    );
  }
  if (splitType === "percentage") {
    return (
      <SplitEditor
        members={splitMembers}
        mode="percent"
        splits={percentages}
        amount={100}
        onChange={onPercentagesChange}
      />
    );
  }
  return null;
}

interface ConvertPaidByCategoryFieldsProps {
  t: Translate;
  paidBy: string | undefined;
  onPaidByChange: (value: string) => void;
  category: CashOutCategory;
  onCategoryChange: (value: CashOutCategory) => void;
  splitMembers: SplitMember[];
}

export function ConvertPaidByCategoryFields({
  t,
  paidBy,
  onPaidByChange,
  category,
  onCategoryChange,
  splitMembers,
}: ConvertPaidByCategoryFieldsProps) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
      <div className="space-y-2">
        <Label htmlFor="paid_by">{t("events.convert.paidBy")} *</Label>
        <Select value={paidBy} onValueChange={onPaidByChange}>
          <SelectTrigger id="paid_by" className="bg-background">
            <SelectValue placeholder="—" />
          </SelectTrigger>
          <SelectContent>
            {splitMembers.map((m) => (
              <SelectItem key={m.id} value={m.id}>
                {m.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="space-y-2">
        <Label htmlFor="category">
          {t("events.convert.categories")} *
        </Label>
        <Select
          value={category}
          onValueChange={(v) => onCategoryChange(v as CashOutCategory)}
        >
          <SelectTrigger id="category" className="bg-background">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {CONVERT_CATEGORIES.map((c) => (
              <SelectItem key={c} value={c}>
                {t(`cashOut.category.${c}`)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
    </div>
  );
}

interface ConvertDescriptionFieldsProps {
  t: Translate;
  lineItemDescription: string;
  onLineItemDescriptionChange: (value: string) => void;
  notes: string;
  onNotesChange: (value: string) => void;
}

export function ConvertDescriptionFields({
  t,
  lineItemDescription,
  onLineItemDescriptionChange,
  notes,
  onNotesChange,
}: ConvertDescriptionFieldsProps) {
  return (
    <>
      <div className="space-y-2">
        <Label htmlFor="line_item_description">
          {t("events.convert.lineItemDescription")}
        </Label>
        <Input
          id="line_item_description"
          value={lineItemDescription}
          onChange={(e) => onLineItemDescriptionChange(e.target.value)}
          className="bg-background"
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="notes">{t("events.convert.notes")}</Label>
        <Textarea
          id="notes"
          value={notes}
          onChange={(e) => onNotesChange(e.target.value)}
          rows={2}
          className="bg-background"
        />
      </div>
    </>
  );
}

interface ConvertDialogFooterProps {
  t: Translate;
  submitting: boolean;
  canSubmit: boolean;
  onCancel: () => void;
}

export function ConvertDialogFooter({
  t,
  submitting,
  canSubmit,
  onCancel,
}: ConvertDialogFooterProps) {
  return (
    <DialogFooter>
      <Button
        type="button"
        variant="outline"
        onClick={onCancel}
        disabled={submitting}
      >
        {t("common.cancel")}
      </Button>
      <Button type="submit" disabled={!canSubmit || submitting}>
        {submitting ? (
          <>
            <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            {t("common.loading")}
          </>
        ) : (
          t("events.convert.submit")
        )}
      </Button>
    </DialogFooter>
  );
}
