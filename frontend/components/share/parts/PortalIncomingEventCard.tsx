"use client";

import { CalendarDays, CheckCircle2 } from "lucide-react";

import {
  Card,
  CardContent,
} from "@/components/cash-out/ui/card";
import { Button } from "@/components/members/ui/button";
import { useLocale } from "@/components/members/context/locale-context";
import type { EventListResponse } from "@/components/events/types/event";

export function PortalIncomingEventCard({
  event,
  dateLabel,
  onOpen,
  onBrowse,
}: {
  event: EventListResponse | null;
  dateLabel: string;
  onOpen: (eventId: string) => void;
  onBrowse: () => void;
}) {
  const { t } = useLocale();

  return (
    <Card className="duo-glass h-full rounded-[var(--duo-radius)]">
      <CardContent className="flex h-full flex-col justify-between gap-4 p-4">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-primary">
            <CalendarDays className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
              {t("share.portal.incomingEvent")}
            </p>
            {event ? (
              <>
                <p className="truncate text-sm font-semibold text-foreground">
                  {event.title}
                </p>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {dateLabel}
                  {event.location ? ` · ${event.location}` : ""} ·{" "}
                  {t("share.portal.votes", { count: event.vote_count })}
                </p>
                {event.is_joined ? (
                  <span className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-medium text-accent">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {t("share.portal.youAreIn")}
                  </span>
                ) : null}
              </>
            ) : (
              <p className="text-sm text-muted-foreground">
                {t("share.portal.noIncomingEvent")}
              </p>
            )}
          </div>
        </div>
        <Button
          variant="outline"
          className="h-9 w-full rounded-xl"
          onClick={() => (event ? onOpen(event.id) : onBrowse())}
        >
          {event
            ? t("share.portal.viewEvent")
            : t("share.portal.nav.events")}
        </Button>
      </CardContent>
    </Card>
  );
}
