"use client";

import { Button } from "@/components/members/ui/button";
import {
  Check,
  Loader2,
  Pencil,
  Trash2,
  UserCheck,
  Wallet,
  X,
  XCircle,
} from "lucide-react";
import type { EventDetailResponse } from "@/components/events/types/event";

export function EventActionBar({
  event,
  myVote,
  isMutating,
  isOpen,
  isVotingClosed,
  canManage,
  acting,
  onVote,
  onCloseVoting,
  onConvert,
  onEdit,
  onDelete,
  t,
}: {
  event: EventDetailResponse;
  myVote?: { vote_kind: "yes" | "no" };
  isMutating: boolean;
  isOpen: boolean;
  isVotingClosed: boolean;
  canManage: boolean;
  acting: boolean;
  onVote: (kind: "yes" | "no") => void;
  onCloseVoting: () => void;
  onConvert: () => void;
  onEdit: () => void;
  onDelete: () => void;
  t: (k: string) => string;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      {isOpen && (
        <>
          <Button
            type="button"
            variant={myVote?.vote_kind === "yes" ? "default" : "outline"}
            onClick={() => onVote("yes")}
            disabled={isMutating}
            size="sm"
            className="h-9"
          >
            {acting && myVote?.vote_kind === "yes" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : myVote?.vote_kind === "yes" ? (
              <Check className="mr-1.5 h-3.5 w-3.5" />
            ) : (
              <UserCheck className="mr-1.5 h-3.5 w-3.5" />
            )}
            {t("events.vote.join")}
          </Button>
          <Button
            type="button"
            variant={myVote?.vote_kind === "no" ? "default" : "outline"}
            onClick={() => onVote("no")}
            disabled={isMutating}
            size="sm"
            className="h-9"
          >
            {acting && myVote?.vote_kind === "no" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : myVote?.vote_kind === "no" ? (
              <X className="mr-1.5 h-3.5 w-3.5" />
            ) : (
              <XCircle className="mr-1.5 h-3.5 w-3.5" />
            )}
            {t("events.vote.decline")}
          </Button>
        </>
      )}
      {canManage && isOpen && (
        <Button
          type="button"
          variant="outline"
          onClick={onCloseVoting}
          disabled={isMutating}
          size="sm"
          className="h-9"
        >
          {t("events.detail.closeVoting")}
        </Button>
      )}
      {canManage && isVotingClosed && (
        <Button
          type="button"
          onClick={onConvert}
          disabled={isMutating}
          size="sm"
          className="h-9"
        >
          <Wallet className="mr-1.5 h-3.5 w-3.5" />
          {t("events.detail.convert")}
        </Button>
      )}
      {canManage && (
        <>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-9"
            onClick={onEdit}
          >
            <Pencil className="mr-1.5 h-3.5 w-3.5" />
            {t("events.modal.edit")}
          </Button>
          <Button
            type="button"
            variant="ghost"
            onClick={onDelete}
            disabled={isMutating}
            size="sm"
            className="h-9 text-destructive hover:text-destructive hover:bg-destructive/10 ml-auto"
          >
            <Trash2 className="mr-1.5 h-3.5 w-3.5" />
            {t("events.detail.delete")}
          </Button>
        </>
      )}
    </div>
  );
}
