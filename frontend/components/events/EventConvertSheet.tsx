"use client";

import { useMemo } from "react";
import { toast } from "sonner";

import { CashOutForm } from "@/components/CashOutForm";
import { SidePanel } from "@/components/members/ui/side-panel";
import { eventApi } from "@/components/events/api/event";
import { useLocale } from "@/components/members/context/locale-context";
import type {
  CashOutCreate,
  CashOutUpdate,
} from "@/components/cash-out/types/cash-out";
import type { EventDetailResponse } from "@/components/events/types/event";
import type { MemberResponse } from "@/components/members/types/member";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  tenantId: string;
  event: EventDetailResponse;
  members: MemberResponse[];
  onSuccess: (cashOutId: string) => void;
}

/**
 * Create an expense from an event without a second, parallel form.
 *
 * The normal cash-out sheet is reused: only the line item is seeded with the
 * event's attendees. Payer, split mode, amounts, discount and notes remain
 * ordinary cash-out choices.
 */
export function EventConvertSheet({
  open,
  onOpenChange,
  tenantId,
  event,
  members,
  onSuccess,
}: Props) {
  const { t } = useLocale();

  const attendeeIds = useMemo(
    () =>
      Array.from(
        new Set(
          event.votes
            .filter((vote) => vote.vote_kind === "yes")
            .map((vote) => vote.voter_member_id),
        ),
      ),
    [event.votes],
  );

  const prefill = useMemo(
    () => ({
      title: event.title,
      category: "booking" as const,
      line_items: [
        {
          description: event.title,
          quantity: 1,
          unit_price: 0,
          discount_amount: 0,
          split_type: "equal" as const,
          participant_ids: attendeeIds,
        },
      ],
      notes: event.description ?? "",
    }),
    [event.title, event.description, attendeeIds],
  );

  const handleSubmit = async (data: CashOutCreate | CashOutUpdate) => {
    const payload = data as CashOutCreate;
    try {
      const result = await eventApi.convert(tenantId, event.id, {
        paid_by_member_id: payload.paid_by,
        title: payload.title,
        category: payload.category,
        discount_amount: payload.discount_amount,
        line_items: payload.line_items,
        notes: payload.notes,
      });
      toast.success(t("events.detail.convertSuccess"));
      onSuccess(result.cash_out_id);
    } catch (err) {
      console.error(err);
      toast.error(t("events.modal.actionFailed"));
    }
  };

  return (
    <SidePanel
      open={open}
      onClose={() => onOpenChange(false)}
      showBackdrop
      ariaLabel={t("events.convert.sheetTitle")}
      className="overflow-hidden"
    >
      <div className="flex min-h-0 flex-1 flex-col">
        <header className="shrink-0 border-b border-border bg-gradient-to-br from-primary/10 via-card to-card px-5 py-4 pr-14 md:px-6 md:py-5">
          <p className="text-[11px] font-medium uppercase tracking-wide text-primary">
            {t("events.convert.sheetEyebrow")}
          </p>
          <h2 className="mt-1 font-heading text-lg font-semibold tracking-tight text-foreground md:text-xl">
            {t("events.convert.sheetTitle")}
          </h2>
          <p className="mt-1 max-w-2xl text-sm leading-relaxed text-muted-foreground">
            {t("events.convert.sheetDescription", {
              count: attendeeIds.length,
              name: event.title,
            })}
          </p>
          {attendeeIds.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {event.votes
                .filter((vote) => vote.vote_kind === "yes")
                .map((vote) => (
                  <span
                    key={vote.id}
                    className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-primary/20 bg-primary/10 px-2.5 py-1 text-[11px] font-medium text-primary"
                  >
                    <span className="inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-primary/15 text-[9px]">
                      {vote.voter_name_snapshot.slice(0, 1)}
                    </span>
                    <span className="truncate">{vote.voter_name_snapshot}</span>
                  </span>
                ))}
            </div>
          )}
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6">
          <CashOutForm
            key={event.id}
            tenantId={tenantId}
            members={members}
            prefill={prefill}
            onSubmit={handleSubmit}
            onCancel={() => onOpenChange(false)}
            submitLabel={t("events.convert.submit")}
          />
        </div>
      </div>
    </SidePanel>
  );
}
