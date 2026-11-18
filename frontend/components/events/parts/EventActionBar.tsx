"use client";

import { Button } from "@/components/members/ui/button";
import {
  Bell,
  Check,
  Loader2,
  Lock,
  Pencil,
  Trash2,
  UserCheck,
  Wallet,
  X,
  XCircle,
} from "lucide-react";

export function EventActionBar({
  myVote,
  isMutating,
  isOpen,
  canManage,
  canCreateExpense,
  canRsvp = true,
  acting,
  onVote,
  onCloseVoting,
  onConvert,
  onEdit,
  onDelete,
  onNotify,
  t,
}: {
  myVote?: { vote_kind: "yes" | "no" };
  isMutating: boolean;
  isOpen: boolean;
  canManage: boolean;
  canCreateExpense: boolean;
  canRsvp?: boolean;
  acting: boolean;
  onVote: (kind: "yes" | "no") => void;
  onCloseVoting: () => void;
  onConvert: () => void;
  onEdit: () => void;
  onDelete: () => void;
  onNotify: () => void;
  t: (k: string) => string;
}) {
  return (
    <div className="space-y-3">
      {isOpen &&
        (canRsvp ? (
          <div className="grid grid-cols-2 gap-2">
            <Button
              type="button"
              variant={myVote?.vote_kind === "yes" ? "default" : "outline"}
              onClick={() => onVote("yes")}
              disabled={isMutating}
              className="h-10 min-w-0"
            >
              {acting ? (
                <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
              ) : myVote?.vote_kind === "yes" ? (
                <Check className="mr-1.5 h-3.5 w-3.5" />
              ) : (
                <UserCheck className="mr-1.5 h-3.5 w-3.5" />
              )}
              <span className="truncate">{t("events.vote.join")}</span>
            </Button>
            <Button
              type="button"
              variant={myVote?.vote_kind === "no" ? "default" : "outline"}
              onClick={() => onVote("no")}
              disabled={isMutating}
              className="h-10 min-w-0"
            >
              {acting ? (
                <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
              ) : myVote?.vote_kind === "no" ? (
                <X className="mr-1.5 h-3.5 w-3.5" />
              ) : (
                <XCircle className="mr-1.5 h-3.5 w-3.5" />
              )}
              <span className="truncate">{t("events.vote.decline")}</span>
            </Button>
          </div>
        ) : (
          <p className="rounded-lg border border-dashed border-border bg-muted/30 px-3 py-2 text-xs text-muted-foreground">
            {t("share.portal.rsvpAccountOnly")}
          </p>
        ))}

      {canManage && (
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          {canCreateExpense && (
            <Button
              type="button"
              onClick={onConvert}
              disabled={isMutating}
              className="h-10 w-full sm:w-auto"
              title={isOpen ? t("events.detail.convertNeedsClose") : undefined}
            >
              <Wallet className="mr-1.5 h-4 w-4" />
              {t("events.detail.convert")}
            </Button>
          )}

          <div className="grid grid-cols-2 gap-2 sm:ml-auto sm:flex sm:items-center">
            <Button
              type="button"
              variant="outline"
              onClick={onNotify}
              disabled={isMutating}
              className="h-10 px-2 sm:px-3"
              aria-label={t("events.detail.notify")}
              title={t("events.detail.notify")}
            >
              <Bell className="h-4 w-4" />
              <span className="ml-1.5 hidden text-xs sm:inline">
                {t("events.detail.notify")}
              </span>
            </Button>
            {isOpen && (
              <Button
                type="button"
                variant="outline"
                onClick={onCloseVoting}
                disabled={isMutating}
                className="h-10 px-2 sm:px-3"
                aria-label={t("events.detail.closeVoting")}
                title={t("events.detail.closeVoting")}
              >
                {acting ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Lock className="h-4 w-4" />
                )}
                <span className="ml-1.5 hidden text-xs sm:inline">
                  {t("events.detail.closeVoting")}
                </span>
              </Button>
            )}
            <Button
              type="button"
              variant="outline"
              onClick={onEdit}
              disabled={isMutating}
              className="h-10 px-2 sm:px-3"
              aria-label={t("events.modal.edit")}
              title={t("events.modal.edit")}
            >
              <Pencil className="h-4 w-4" />
              <span className="ml-1.5 hidden text-xs sm:inline">
                {t("events.modal.edit")}
              </span>
            </Button>
            <Button
              type="button"
              variant="ghost"
              onClick={onDelete}
              disabled={isMutating}
              className="h-10 px-2 text-destructive hover:bg-destructive/10 hover:text-destructive sm:px-3"
              aria-label={t("events.detail.delete")}
              title={t("events.detail.delete")}
            >
              <Trash2 className="h-4 w-4" />
              <span className="ml-1.5 hidden text-xs sm:inline">
                {t("events.detail.delete")}
              </span>
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
