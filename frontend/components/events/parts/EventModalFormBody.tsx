"use client";

import { EventMetaCard } from "./EventMetaCard";
import { EventFormFields } from "./EventFormFields";
import { EventVoterBreakdown } from "./EventVoterBreakdown";
import type { EventDetailResponse } from "@/components/events/types/event";
import type { EventFormState } from "./event-modal-types";

interface EventModalFormBodyProps {
  mode: "create" | "view";
  event: EventDetailResponse | null;
  editing: boolean;
  isOpen: boolean;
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
  t: (k: string) => string;
}

/** Two-column body of the modal — event meta/form on the left, roster on the right. */
export function EventModalFormBody({
  mode,
  event,
  editing,
  isOpen,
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
  t,
}: EventModalFormBodyProps) {
  return (
    <div className="flex-1 overflow-y-auto p-5 lg:p-6">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Left column — meta (view) or form (create/edit) */}
        <div className="lg:col-span-2 space-y-5">
          {mode === "view" && event && !editing ? (
            <EventMetaCard
              ev={event}
              tenantId={tenantId}
              intlLocale={intlLocale}
              t={t}
            />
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
        <div className="lg:col-span-1 space-y-5">
          {mode === "view" && event && !editing && isOpen ? (
            <EventVoterBreakdown
              yesVoters={yesVoters}
              noVoters={noVoters}
              pendingMembers={pendingMembers}
              t={t}
            />
          ) : (
            <div className="rounded-xl border border-dashed border-border bg-background/40 p-4 text-xs text-muted-foreground space-y-2">
              <p className="font-semibold uppercase tracking-wider text-foreground/70 text-[10px]">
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
