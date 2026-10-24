"use client";

import { Button } from "@/components/members/ui/button";
import { ArrowLeft } from "lucide-react";
import { EventStatusPill } from "@/components/events/EventStatusPill";
import { cn } from "@/components/parts/helpers/utils";
import type { EventListResponse } from "@/components/events/types/event";
import { STATUS_HEADER } from "./event-modal-helpers";

/** Big hero header — eyebrow + title + status pill. Tint matches status. */
export function EventModalHero({
  eyebrow,
  title,
  status,
  rightSlot,
  onBack,
  backLabel,
}: {
  eyebrow: string;
  title: string;
  status?: EventListResponse["status"];
  rightSlot?: React.ReactNode;
  onBack?: () => void;
  backLabel?: string;
}) {
  const cfg = status ? STATUS_HEADER[status] : null;
  return (
    <div
      className={cn(
        "relative shrink-0 border-b border-border bg-gradient-to-br",
        cfg?.tint ?? "from-muted/30 to-transparent",
      )}
    >
      <div className="flex items-start gap-2 p-5 pb-4">
        {onBack && (
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            className="h-8 w-8 -ml-2 shrink-0"
            onClick={onBack}
            aria-label={backLabel ?? "Back"}
          >
            <ArrowLeft className="h-4 w-4" />
          </Button>
        )}
        <div className="min-w-0 flex-1">
          <p className="text-[11px] uppercase tracking-wider text-muted-foreground font-medium">
            {eyebrow}
          </p>
          <h3 className="font-heading text-xl font-semibold text-foreground mt-1 break-words">
            {title || "—"}
          </h3>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {status && <EventStatusPill status={status} />}
          {rightSlot}
        </div>
      </div>
    </div>
  );
}
