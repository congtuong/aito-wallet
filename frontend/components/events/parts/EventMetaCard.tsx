"use client";

import {
  CalendarDays,
  ExternalLink,
  MapPin,
  Users,
  Wallet,
} from "lucide-react";
import type { EventDetailResponse } from "@/components/events/types/event";

/** Compact meta card for view mode — host / time / location / share / cash-out. */
export function EventMetaCard({
  ev,
  tenantId,
  intlLocale,
  t,
}: {
  ev: EventDetailResponse;
  tenantId: string;
  intlLocale: string;
  t: (k: string) => string;
}) {

  return (
    <div className="rounded-xl border border-border bg-background/60 p-4 space-y-3">
      <MetaRow icon={<Users className="h-3.5 w-3.5" />}>
        <span>
          {t("events.detail.host")}{" "}
          <span className="font-medium text-foreground">
            {ev.created_by_name}
          </span>
        </span>
        <span className="text-muted-foreground">·</span>
        <span>
          {ev.vote_count} {t("events.detail.voters")}
        </span>
      </MetaRow>
      {ev.start_time && (
        <MetaRow icon={<CalendarDays className="h-3.5 w-3.5" />}>
          <span>
            {new Date(ev.start_time).toLocaleString(intlLocale, {
              dateStyle: "medium",
              timeStyle: "short",
            })}
            {ev.end_time
              ? ` – ${new Date(ev.end_time).toLocaleTimeString(intlLocale, {
                  timeStyle: "short",
                })}`
              : ""}
          </span>
        </MetaRow>
      )}
      {ev.location && (
        <MetaRow icon={<MapPin className="h-3.5 w-3.5" />}>
          <span className="truncate">{ev.location}</span>
        </MetaRow>
      )}
      {/* Share link removed: per-event voting is tenant-member-only.
          The SubscribeIcalDialog remains as the only way to share event
          timing externally. */}
      {ev.status === "converted" && ev.cash_out_id && (
        <a
          href={`/t/${tenantId}/finance?cashOut=${ev.cash_out_id}`}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline pt-1"
        >
          <Wallet className="h-3 w-3" />
          {t("events.modal.viewExpense")}
          <ExternalLink className="h-3 w-3" />
        </a>
      )}
      {ev.description && (
        <p className="text-sm text-foreground/90 whitespace-pre-wrap pt-3 mt-1 border-t border-border/60 leading-relaxed">
          {ev.description}
        </p>
      )}
    </div>
  );
}

function MetaRow({
  icon,
  children,
}: {
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-start gap-2.5 text-xs text-muted-foreground">
      <span className="mt-0.5 text-muted-foreground shrink-0">{icon}</span>
      <span className="flex items-center gap-2 flex-wrap min-w-0">
        {children}
      </span>
    </div>
  );
}
