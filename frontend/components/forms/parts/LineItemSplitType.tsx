import { Label } from "@/components/settings/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/transactions/ui/select";
import type { CashOutLineItemCreate, SplitType } from "@/components/cash-out/types/cash-out";
import type { FormTranslator } from "./form-translator";

interface LineItemSplitTypeProps {
  item: CashOutLineItemCreate;
  index: number;
  onUpdateSplitType: (index: number, splitType: SplitType) => void;
  t: FormTranslator;
}

/** Split-mode selector plus the description of the selected split mode. */
export function LineItemSplitType({
  item,
  index,
  onUpdateSplitType,
  t,
}: LineItemSplitTypeProps) {
  return (
    <div className="grid gap-3 md:grid-cols-[220px_1fr] md:items-end">
      <div className="space-y-1">
        <Label htmlFor={`line-item-split-type-${index}`} className="text-xs text-foreground">
          {t("cashOut.form.lineItems.splitType")}
        </Label>
        <Select
          value={item.split_type}
          onValueChange={(value) =>
            onUpdateSplitType(index, value as SplitType)
          }
        >
          <SelectTrigger
            id={`line-item-split-type-${index}`}
            aria-label={t("cashOut.form.lineItems.splitType")}
            className="bg-background"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="equal">{t("cashOut.split.equal")}</SelectItem>
            <SelectItem value="custom">{t("cashOut.split.custom")}</SelectItem>
            <SelectItem value="percentage">
              {t("cashOut.split.percentage")}
            </SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div className="rounded-lg border border-border bg-muted/40 px-3 py-2 text-sm text-muted-foreground">
        {item.split_type === "equal" && t("cashOut.split.desc.equal")}
        {item.split_type === "custom" && t("cashOut.split.desc.custom")}
        {item.split_type === "percentage" && t("cashOut.split.desc.percentage")}
      </div>
    </div>
  );
}
