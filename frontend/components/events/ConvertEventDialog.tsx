"use client";

import { useEffect, useMemo, useState } from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { AmountInput } from "@/components/forms/AmountInput";
import { SplitEditor, type SplitMember } from "@/components/forms/SplitEditor";
import { eventApi } from "@/lib/api";
import { useLocale } from "@/lib/locale-context";
import type {
  EventConvertRequest,
  EventSplitType,
  EventVoteResponse,
  MemberResponse,
  CashOutCategory,
} from "@/lib/types";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  tenantId: string;
  eventId: string;
  voters: EventVoteResponse[];
  memberLookup: Record<string, MemberResponse>;
  onSuccess: (cashOutId: string) => void;
}

const CATEGORIES: CashOutCategory[] = [
  "booking",
  "ministop",
  "coaching",
  "equipment",
  "other",
];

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

  const canSubmit =
    totalAmount > 0 && !!paidBy && !!category && customValid && percentageValid;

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
      <DialogContent className="sm:max-w-lg rounded-xl p-0 overflow-hidden border-border">
        <form onSubmit={submit} className="space-y-4 p-6">
          <DialogHeader>
            <DialogTitle className="text-lg font-semibold">
              {t("events.convert.title")}
            </DialogTitle>
            <p className="text-sm text-muted-foreground">
              {t("events.convert.subtitle", { count: voters.length })}
            </p>
          </DialogHeader>

          <div className="space-y-2">
            <Label htmlFor="total_amount">
              {t("events.convert.totalAmount")} *
            </Label>
            <AmountInput
              value={totalAmount}
              onChange={setTotalAmount}
              className="w-full"
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="split_type">{t("events.convert.splitType")}</Label>
            <Select value={splitType} onValueChange={(v) => setSplitType(v as EventSplitType)}>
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

          {splitType === "custom" && (
            <SplitEditor
              members={splitMembers}
              mode="exact"
              splits={splits}
              amount={totalAmount}
              onChange={setSplits}
            />
          )}
          {splitType === "equal" && (
            <SplitEditor
              members={splitMembers}
              mode="equal"
              splits={splits}
              amount={totalAmount}
              onChange={setSplits}
            />
          )}
          {splitType === "percentage" && (
            <SplitEditor
              members={splitMembers}
              mode="percent"
              splits={percentages}
              amount={100}
              onChange={setPercentages}
            />
          )}

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-2">
              <Label htmlFor="paid_by">{t("events.convert.paidBy")} *</Label>
              <Select value={paidBy} onValueChange={setPaidBy}>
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
                onValueChange={(v) => setCategory(v as CashOutCategory)}
              >
                <SelectTrigger id="category" className="bg-background">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {CATEGORIES.map((c) => (
                    <SelectItem key={c} value={c}>
                      {t(`cashOut.category.${c}`)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="line_item_description">
              {t("events.convert.lineItemDescription")}
            </Label>
            <Input
              id="line_item_description"
              value={lineItemDescription}
              onChange={(e) => setLineItemDescription(e.target.value)}
              className="bg-background"
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="notes">{t("events.convert.notes")}</Label>
            <Textarea
              id="notes"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={2}
              className="bg-background"
            />
          </div>

          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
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
        </form>
      </DialogContent>
    </Dialog>
  );
}
