import { Input } from "@/components/settings/ui/input";
import { Label } from "@/components/settings/ui/label";
import { cn } from "@/components/parts/helpers/utils";
import { digitsOnly } from "@/components/forms/helpers/numeric-input";
import { formatVnd } from "@/lib/api";
import {
  allocateSlots,
  lineItemSubtotal,
} from "@/components/cash-out/helpers/cash-out-helpers";
import type { CashOutLineItemCreate } from "@/components/cash-out/types/cash-out";
import type { MemberResponse } from "@/components/members/types/member";
import type { LineItemFieldErrors } from "@/components/forms/line-item-types";
import type { FormTranslator } from "./form-translator";

interface LineItemParticipantsProps {
  item: CashOutLineItemCreate;
  index: number;
  members: MemberResponse[];
  fieldErrors?: LineItemFieldErrors;
  onToggleParticipant: (index: number, memberId: string) => void;
  onUpdateSplitValue: (
    index: number,
    splitField: "custom_amounts" | "percentages",
    memberId: string,
    value: number,
  ) => void;
  onUpdateSlotCount: (index: number, memberId: string, count: number) => void;
  t: FormTranslator;
}

/** Participant picker of one line item, with its per-member split inputs. */
export function LineItemParticipants({
  item,
  index,
  members,
  fieldErrors,
  onToggleParticipant,
  onUpdateSplitValue,
  onUpdateSlotCount,
  t,
}: LineItemParticipantsProps) {
  const participantCount = item.participant_ids.length;
  const isEqualSplit = item.split_type === "equal";
  const selectedMembers = members.filter((member) =>
    item.participant_ids.includes(member.id),
  );
  const totalSlots = selectedMembers.reduce(
    (sum, member) => sum + (item.participant_slots?.[member.id] ?? 1),
    0,
  );
  const shares = isEqualSplit
    ? allocateSlots(
        lineItemSubtotal(item.quantity, item.unit_price) -
          (item.discount_amount ?? 0),
        item.participant_ids,
        item.participant_slots,
      )
    : {};

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <Label className="text-xs text-foreground">
          {t("cashOut.form.lineItems.splitAmong")}
        </Label>
        <span
          className={cn(
            "text-xs",
            fieldErrors?.participants
              ? "text-destructive font-medium"
              : "text-muted-foreground",
          )}
        >
          {participantCount === 0
            ? t("cashOut.form.lineItems.noParticipants")
            : t("cashOut.form.lineItems.membersCount", {
                count: participantCount,
              })}
        </span>
      </div>
      <div
        className={cn(
          "grid gap-2 sm:grid-cols-2 rounded-lg p-1",
          fieldErrors?.participants && "ring-1 ring-destructive/40",
        )}
      >
        {members.map((member) => (
          <label
            key={`${item.description}-${member.id}-${index}`}
            className="flex items-center gap-2 rounded-md border border-border px-3 py-2 text-sm bg-background/50 hover:bg-background transition-colors cursor-pointer"
          >
            <input
              type="checkbox"
              id={`line-item-participant-${index}-${member.id}`}
              checked={item.participant_ids.includes(member.id)}
              onChange={() => onToggleParticipant(index, member.id)}
              className="h-4 w-4 rounded border-border bg-background text-primary focus:ring-primary"
            />
            <span className="min-w-0 flex-1 truncate text-foreground">
              {member.name}
            </span>
            {item.split_type === "custom" &&
              item.participant_ids.includes(member.id) && (
                <Input
                  type="number"
                  id={`line-item-custom-amount-${index}-${member.id}`}
                  aria-label={`${t("cashOut.form.lineItems.allocated")} — ${member.name}`}
                  inputMode="numeric"
                  pattern="[0-9]*"
                  min={0}
                  step={1000}
                  value={item.custom_amounts?.[member.id] ?? 0}
                  onClick={(event) => event.stopPropagation()}
                  onChange={(event) =>
                    onUpdateSplitValue(
                      index,
                      "custom_amounts",
                      member.id,
                      parseInt(digitsOnly(event.target.value), 10) || 0,
                    )
                  }
                  className="w-28 bg-background h-8 text-xs"
                />
              )}
            {item.split_type === "percentage" &&
              item.participant_ids.includes(member.id) && (
                <Input
                  type="number"
                  id={`line-item-percentage-${index}-${member.id}`}
                  aria-label={`${t("cashOut.form.lineItems.totalPercentage")} — ${member.name}`}
                  inputMode="numeric"
                  pattern="[0-9]*"
                  min={0}
                  max={100}
                  step={1}
                  value={item.percentages?.[member.id] ?? 0}
                  onClick={(event) => event.stopPropagation()}
                  onChange={(event) =>
                    onUpdateSplitValue(
                      index,
                      "percentages",
                      member.id,
                      parseInt(digitsOnly(event.target.value), 10) || 0,
                    )
                  }
                  className="w-24 bg-background h-8 text-xs"
                />
              )}
            {isEqualSplit && item.participant_ids.includes(member.id) && (
              <span className="flex shrink-0 items-center gap-1">
                <span className="text-[11px] font-medium text-muted-foreground">
                  {t("cashOut.form.lineItems.slotCount")}
                </span>
                <Input
                  type="number"
                  id={`line-item-slot-count-${index}-${member.id}`}
                  aria-label={t("cashOut.form.lineItems.slotCountFor", {
                    name: member.name,
                  })}
                  inputMode="numeric"
                  pattern="[0-9]*"
                  min={1}
                  step={1}
                  value={item.participant_slots?.[member.id] ?? 1}
                  onClick={(event) => event.stopPropagation()}
                  onChange={(event) =>
                    onUpdateSlotCount(
                      index,
                      member.id,
                      parseInt(digitsOnly(event.target.value), 10) || 1,
                    )
                  }
                  className="h-8 w-16 bg-background text-xs"
                />
              </span>
            )}
          </label>
        ))}
      </div>
      {isEqualSplit && participantCount > 0 && (
        <div className="space-y-1">
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span>{t("cashOut.form.lineItems.totalSlots")}</span>
            <span>
              {t("cashOut.form.lineItems.slotsSummary", {
                slots: totalSlots,
                count: participantCount,
              })}
            </span>
          </div>
          <ul className="grid gap-1 sm:grid-cols-2">
            {selectedMembers.map((member) => (
              <li
                key={member.id}
                className="flex items-center justify-between gap-2 rounded-md bg-muted/40 px-2 py-1 text-xs"
              >
                <span className="min-w-0 truncate text-foreground">
                  {member.name}
                </span>
                <span className="shrink-0 font-medium text-muted-foreground">
                  {formatVnd(shares[member.id] ?? 0)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {item.split_type === "custom" && (
        <p className="text-xs text-muted-foreground">
          {t("cashOut.form.lineItems.allocated")}:{" "}
          {formatVnd(
            item.participant_ids.reduce(
              (sum, participantId) =>
                sum + (item.custom_amounts?.[participantId] ?? 0),
              0,
            ),
          )}
        </p>
      )}
      {item.split_type === "percentage" && (
        <p className="text-xs text-muted-foreground">
          {t("cashOut.form.lineItems.totalPercentage")}:{" "}
          {item.participant_ids.reduce(
            (sum, participantId) =>
              sum + (item.percentages?.[participantId] ?? 0),
            0,
          )}
          %
        </p>
      )}
    </div>
  );
}
