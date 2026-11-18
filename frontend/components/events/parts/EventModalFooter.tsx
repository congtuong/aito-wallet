"use client";

import { Button } from "@/components/members/ui/button";
import { CalendarPlus, Loader2 } from "lucide-react";
import { EventActionBar } from "./EventActionBar";
import type { EventDetailResponse } from "@/components/events/types/event";

interface EventModalFooterProps {
  mode: "create" | "view";
  event: EventDetailResponse | null;
  editing: boolean;
  submitting: boolean;
  isMutating: boolean;
  isOpen: boolean;
  isConverted: boolean;
  canManage: boolean;
  canCreateExpense: boolean;
  canRsvp?: boolean;
  acting: boolean;
  myVote?: { vote_kind: "yes" | "no" };
  onVote: (kind: "yes" | "no") => void;
  onCloseVoting: () => void;
  onConvert: () => void;
  onEdit: () => void;
  onDelete: () => void;
  onNotify: () => void;
  onCancelEdit: () => void;
  onClose: () => void;
  t: (k: string) => string;
}

/** Sticky footer of the modal — action bar in view mode, submit actions otherwise. */
export function EventModalFooter({
  mode,
  event,
  editing,
  submitting,
  isMutating,
  isOpen,
  isConverted,
  canManage,
  canCreateExpense,
  canRsvp = true,
  acting,
  myVote,
  onVote,
  onCloseVoting,
  onConvert,
  onEdit,
  onDelete,
  onNotify,
  onCancelEdit,
  onClose,
  t,
}: EventModalFooterProps) {
  if (mode === "view" && event && !editing) {
    // A converted event has the invoice card in the body; a closed event
    // without manager rights has no actions at all.
    if (isConverted || (!isOpen && !canManage)) return null;
  }

  return (
    <div className="shrink-0 border-t border-border bg-card/95 supports-[backdrop-filter]:bg-card/70 supports-[backdrop-filter]:backdrop-blur-md">
      {mode === "view" && event && !editing ? (
        <div className="px-5 lg:px-6 py-3">
          <EventActionBar
            myVote={myVote}
            isMutating={isMutating}
            isOpen={isOpen}
            canManage={canManage}
            canCreateExpense={canCreateExpense}
            canRsvp={canRsvp}
            acting={acting}
            onVote={onVote}
            onCloseVoting={onCloseVoting}
            onConvert={onConvert}
            onEdit={onEdit}
            onDelete={onDelete}
            onNotify={onNotify}
            t={t}
          />
        </div>
      ) : (
        <div className="flex items-center justify-end gap-2 px-5 lg:px-6 py-3">
          {mode === "view" && (
            <Button
              type="button"
              variant="ghost"
              onClick={onCancelEdit}
              disabled={isMutating}
              size="sm"
              className="h-9 mr-auto"
            >
              {t("common.cancel")}
            </Button>
          )}
          <Button
            type="button"
            variant="ghost"
            onClick={onClose}
            disabled={isMutating}
            size="sm"
            className="h-9"
          >
            {t("common.cancel")}
          </Button>
          <Button
            type="submit"
            disabled={isMutating}
            size="sm"
            className="h-9 px-4"
          >
            {submitting ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : mode === "create" ? (
              <>
                <CalendarPlus className="mr-1.5 h-3.5 w-3.5" />
                {t("events.form.submitCreate")}
              </>
            ) : (
              t("events.form.submitUpdate")
            )}
          </Button>
        </div>
      )}
    </div>
  );
}
