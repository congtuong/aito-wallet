"use client";

import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent } from "@/components/finance/ui/dialog";
import type { SplitMember } from "@/components/forms/SplitEditor";
import { eventApi } from "@/components/events/api/event";
import { useLocale } from "@/components/members/context/locale-context";
import type { EventConvertRequest, EventSplitType, EventVoteResponse } from "@/components/events/types/event";
import type { MemberResponse } from "@/components/members/types/member";
import type { CashOutCategory } from "@/lib/types/enums";
import {
  ConvertEventHeader,
  ConvertTotalAmountField,
  ConvertSplitTypeField,
  ConvertSplitEditor,
  ConvertPaidByCategoryFields,
  ConvertDescriptionFields,
  ConvertDialogFooter,
} from "./parts/ConvertEventParts";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  tenantId: string;
  eventId: string;
  voters: EventVoteResponse[];
  memberLookup: Record<string, MemberResponse>;
  onSuccess: (cashOutId: string) => void;
}

interface ConvertibleState {
  totalAmount: number;
  paidBy: string | undefined;
  category: CashOutCategory;
  customValid: boolean;
  percentageValid: boolean;
}

function isConvertible(state: ConvertibleState): boolean {
  return (
    state.totalAmount > 0 &&
    !!state.paidBy &&
    !!state.category &&
    state.customValid &&
    state.percentageValid
  );
}

export function ConvertEventDialog({
  open,
  onOpenChange,
  tenantId,
  eventId,
  voters,
  memberLookup,
  onSuccess,
}: Props) {
  const { t } = useLocale();
  const voterIds = voters.map((v) => v.voter_member_id);

  const splitMembers: SplitMember[] = useMemo(
    () =>
      voterIds.map((id) => {
        const m = memberLookup[id];
        return { id, name: m?.name ?? id.slice(0, 6) };
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [voterIds.join(","), memberLookup],
  );

  const [totalAmount, setTotalAmount] = useState(0);
  const [splitType, setSplitType] = useState<EventSplitType>("equal");
  const [splits, setSplits] = useState<Record<string, number>>({});
  const [percentages, setPercentages] = useState<Record<string, number>>({});
  const [paidBy, setPaidBy] = useState<string | undefined>(undefined);
  const [category, setCategory] = useState<CashOutCategory>("booking");
  const [lineItemDescription, setLineItemDescription] =
    useState("Event expense");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (open) {
      setSplits(Object.fromEntries(voterIds.map((id) => [id, 0])));
      setPercentages(
        Object.fromEntries(
          voterIds.map((id) => [id, Math.floor(100 / Math.max(voterIds.length, 1))]),
        ),
      );
      if (!paidBy && voterIds.length > 0) {
        setPaidBy(voterIds[0]);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, voterIds.join(",")]);

  const splitsTotal = useMemo(
    () => Object.values(splits).reduce((a, b) => a + (Number(b) || 0), 0),
    [splits],
  );
  const percentagesTotal = useMemo(
    () =>
      Object.values(percentages).reduce((a, b) => a + (Number(b) || 0), 0),
    [percentages],
  );

  const customValid =
    splitType !== "custom" || Math.abs(splitsTotal - totalAmount) < 1;
  const percentageValid =
    splitType !== "percentage" || Math.abs(percentagesTotal - 100) < 0.5;

  const canSubmit = isConvertible({
    totalAmount,
    paidBy,
    category,
    customValid,
    percentageValid,
  });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canSubmit || !paidBy) return;
    setSubmitting(true);
    try {
      const payload: EventConvertRequest = {
        paid_by_member_id: paidBy,
        category,
        total_amount: totalAmount,
        split_type: splitType,
        line_item_description: lineItemDescription,
        custom_amounts: splitType === "custom" ? splits : undefined,
        percentages: splitType === "percentage" ? percentages : undefined,
        notes: notes.trim() || undefined,
      };
      const res = await eventApi.convert(tenantId, eventId, payload);
      toast.success(t("events.detail.convertSuccess"));
      onSuccess(res.cash_out_id);
      onOpenChange(false);
    } catch (err) {
      console.error(err);
      toast.error("Failed to convert event");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="rounded-xl p-0 overflow-hidden border-border">
        <form onSubmit={submit} className="space-y-4 p-6">
          <ConvertEventHeader t={t} voterCount={voters.length} />

          <ConvertTotalAmountField
            t={t}
            value={totalAmount}
            onChange={setTotalAmount}
          />

          <ConvertSplitTypeField
            t={t}
            value={splitType}
            onChange={setSplitType}
          />

          <ConvertSplitEditor
            splitType={splitType}
            splitMembers={splitMembers}
            splits={splits}
            percentages={percentages}
            totalAmount={totalAmount}
            onSplitsChange={setSplits}
            onPercentagesChange={setPercentages}
          />

          <ConvertPaidByCategoryFields
            t={t}
            paidBy={paidBy}
            onPaidByChange={setPaidBy}
            category={category}
            onCategoryChange={setCategory}
            splitMembers={splitMembers}
          />

          <ConvertDescriptionFields
            t={t}
            lineItemDescription={lineItemDescription}
            onLineItemDescriptionChange={setLineItemDescription}
            notes={notes}
            onNotesChange={setNotes}
          />

          <ConvertDialogFooter
            t={t}
            submitting={submitting}
            canSubmit={canSubmit}
            onCancel={() => onOpenChange(false)}
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}
