import { Button } from "@/components/members/ui/button";
import { Label } from "@/components/settings/ui/label";
import { Trash2 } from "lucide-react";
import { cn } from "@/components/parts/helpers/utils";
import type { CashOutLineItemCreate, SplitType } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { LineItemFieldErrors } from "@/components/forms/line-item-types";
import type { FormTranslator } from "./form-translator";
import { LineItemHeaderFields } from "./LineItemHeaderFields";
import { LineItemSplitType } from "./LineItemSplitType";
import { LineItemParticipants } from "./LineItemParticipants";

interface LineItemCardProps {
  item: CashOutLineItemCreate;
  index: number;
  isFirst: boolean;
  canRemove: boolean;
  members: MemberResponse[];
  fieldErrors?: LineItemFieldErrors;
  fieldMessage?: string;
  onUpdate: (
    index: number,
    field: keyof CashOutLineItemCreate,
    value: string | number,
  ) => void;
  onUpdateSplitType: (index: number, splitType: SplitType) => void;
  onToggleParticipant: (index: number, memberId: string) => void;
  onUpdateSplitValue: (
    index: number,
    splitField: "custom_amounts" | "percentages",
    memberId: string,
    value: number,
  ) => void;
  onUpdateSlotCount: (index: number, memberId: string, count: number) => void;
  onRemove: (index: number) => void;
  t: FormTranslator;
}

/** One editable line item: header fields, split mode and participants. */
export function LineItemCard({
  item,
  index,
  isFirst,
  canRemove,
  members,
  fieldErrors,
  fieldMessage,
  onUpdate,
  onUpdateSplitType,
  onToggleParticipant,
  onUpdateSplitValue,
  onUpdateSlotCount,
  onRemove,
  t,
}: LineItemCardProps) {
  const hasError =
    Boolean(fieldErrors && Object.values(fieldErrors).some(Boolean)) ||
    Boolean(fieldMessage);

  return (
    <div
      className={cn(
        "space-y-4 rounded-xl border p-4 bg-muted/10",
        hasError
          ? "border-destructive ring-1 ring-destructive/30"
          : "border-border",
      )}
      data-line-item-card
    >
      {fieldMessage && (
        <p className="text-xs font-medium text-destructive" role="alert">
          {fieldMessage}
        </p>
      )}

      <div className="grid gap-3 md:grid-cols-[1.4fr_100px_160px_160px_120px_40px] md:items-end">
        <LineItemHeaderFields
          item={item}
          index={index}
          isFirst={isFirst}
          fieldErrors={fieldErrors}
          onUpdate={onUpdate}
          t={t}
        />
        <div className="space-y-1">
          {isFirst && <Label className="text-xs">&nbsp;</Label>}
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={() => onRemove(index)}
            disabled={!canRemove}
            className="h-9 w-9 hover:bg-destructive/10 hover:text-destructive"
            aria-label="Remove line item"
            title="Remove line item"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </div>

      <LineItemSplitType
        item={item}
        index={index}
        onUpdateSplitType={onUpdateSplitType}
        t={t}
      />

      <LineItemParticipants
        item={item}
        index={index}
        members={members}
        fieldErrors={fieldErrors}
        onToggleParticipant={onToggleParticipant}
        onUpdateSplitValue={onUpdateSplitValue}
        onUpdateSlotCount={onUpdateSlotCount}
        t={t}
      />
    </div>
  );
}
