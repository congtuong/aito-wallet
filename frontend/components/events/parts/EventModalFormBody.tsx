"use client";

import { EventMetaCard } from "./EventMetaCard";
import { EventFormFields } from "./EventFormFields";
import { EventInvoiceCard } from "./EventInvoiceCard";
import { EventVoterBreakdown } from "./EventVoterBreakdown";
import { cn } from "@/components/parts/helpers/utils";
import type { EventDetailResponse } from "@/components/events/types/event";
import type { MemberResponse } from "@/components/members/types/member";
import type { EventFormState } from "./event-modal-types";

interface EventModalFormBodyProps {
  mode: "create" | "view";
  event: EventDetailResponse | null;
  editing: boolean;
  tenantId: string;
  intlLocale: string;
  form: EventFormState;
  setForm: (next: EventFormState) => void;
  readOnly: boolean;
  isMutating: boolean;
  error: string | null;
  yesVoters: { id: string; name: string }[];
  noVoters: { id: string; name: string }[];
  pendingMembers: { id: string; name: string }[];
  currentMember: Pick<MemberResponse, "id" | "name" | "role"> | null;
  members: MemberResponse[];
  canManageRoster?: boolean;
  busyMemberId?: string | null;
  onRecordVote?: (
    member: { id: string; name: string },
    voteKind: "yes" | "no",
  ) => void;
  onRemoveVote?: (member: { id: string; name: string }) => void;
  onChanged: () => void;
  onOpenExpense?: (cashOutId: string) => void;
  t: (k: string) => string;
}

/** Two-column body of the modal — event meta/form on the left, roster on the right. */
export function EventModalFormBody({
  mode,
  event,
  editing,
  tenantId,
  intlLocale,
  form,
  setForm,
  readOnly,
  isMutating,
  error,
  yesVoters,
  noVoters,
  pendingMembers,
  currentMember,
  members,
  canManageRoster = false,
  busyMemberId = null,
  onRecordVote,
  onRemoveVote,
  onChanged,
  onOpenExpense,
  t,
}: EventModalFormBodyProps) {
  const isDetail = mode === "view" && Boolean(event) && !editing;
  return (
    <div className="flex-1 overflow-y-auto p-5 lg:p-6">
      <div
        className={cn(
          "grid grid-cols-1 gap-5",
          !isDetail && "lg:grid-cols-3",
        )}
      >
        {/* Left column — meta (view) or form (create/edit) */}
        <div
          className={cn(
            "min-w-0 space-y-5",
            !isDetail && "lg:col-span-2",
          )}
        >
          {mode === "view" && event && !editing ? (
            <>
              <EventMetaCard
                ev={event}
                intlLocale={intlLocale}
                t={t}
              />
              {event.cash_out_id && (
                <EventInvoiceCard
                  tenantId={tenantId}
                  cashOutId={event.cash_out_id}
                  currentMemberId={currentMember?.id}
                  currentMemberRole={currentMember?.role}
                  eventHostId={event.created_by_member_id}
                  members={members}
                  onOpenExpense={onOpenExpense}
                  onChanged={onChanged}
                  t={t}
                />
              )}
            </>
          ) : (
            <EventFormFields
              form={form}
              setForm={setForm}
              readOnly={readOnly}
              isMutating={isMutating}
              error={error}
              t={t}
            />
          )}
        </div>

        {/* Right column — voter breakdown (view) or guidance (create/edit) */}
        <div
          className={cn(
            "min-w-0 space-y-5",
            !isDetail && "lg:col-span-1",
          )}
        >
          {mode === "view" && event && !editing ? (
            <EventVoterBreakdown
              yesVoters={yesVoters}
              noVoters={noVoters}
              pendingMembers={pendingMembers}
              canManage={canManageRoster}
              busyMemberId={busyMemberId}
              onRecordVote={onRecordVote}
              onRemoveVote={onRemoveVote}
              t={t}
            />
          ) : (
            <div className="rounded-xl border border-dashed border-border bg-background/40 p-4 text-xs text-muted-foreground space-y-2">
              <p className="font-medium text-foreground/70 text-xs">
                {t("events.form.tipsTitle") ?? "Events"}
              </p>
              <p>
                {t("events.form.tipsBody") ??
                  "Ngày, giờ và địa điểm đều không bắt buộc — bạn có thể bổ sung sau."}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
