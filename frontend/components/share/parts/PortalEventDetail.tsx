"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/members/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/finance/ui/dialog";
import { useLocale } from "@/components/members/context/locale-context";
import { eventApi } from "@/lib/api";
import { toIntlLocale } from "@/lib/i18n";
import type {
  EventDetailResponse,
  EventMemberRosterItem,
} from "@/components/events/types/event";

const STATUS_KEY: Record<EventDetailResponse["status"], string> = {
  open: "events.status.open",
  voting_closed: "events.status.votingClosed",
  converted: "events.status.converted",
  cancelled: "events.status.cancelled",
};

function formatDateTime(value: string | null, intlLocale: string): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat(intlLocale, {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

export function PortalEventDetail({
  tenantId,
  eventId,
  canRsvp,
  onClose,
  onChanged,
}: {
  tenantId: string;
  eventId: string | null;
  canRsvp: boolean;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { t, locale } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const [event, setEvent] = useState<EventDetailResponse | null>(null);
  const [roster, setRoster] = useState<EventMemberRosterItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [processing, setProcessing] = useState(false);

  const load = useCallback(async () => {
    if (!eventId) return;
    setIsLoading(true);
    try {
      const [detail, members] = await Promise.all([
        eventApi.get(tenantId, eventId),
        eventApi.listMembers(tenantId, eventId),
      ]);
      setEvent(detail);
      setRoster(members.members);
    } catch {
      setEvent(null);
      setRoster([]);
    } finally {
      setIsLoading(false);
    }
  }, [tenantId, eventId]);

  useEffect(() => {
    if (!eventId) {
      setEvent(null);
      setRoster([]);
      return;
    }
    void load();
  }, [eventId, load]);

  const vote = async (kind: "yes" | "no") => {
    if (!eventId) return;
    setProcessing(true);
    try {
      await eventApi.vote(tenantId, eventId, kind);
      await load();
      onChanged();
    } catch {
      toast.error(t("share.portal.loadFailed"));
    } finally {
      setProcessing(false);
    }
  };

  const unvote = async () => {
    if (!eventId) return;
    setProcessing(true);
    try {
      await eventApi.unvote(tenantId, eventId);
      await load();
      onChanged();
    } catch {
      toast.error(t("share.portal.loadFailed"));
    } finally {
      setProcessing(false);
    }
  };

  const grouped = {
    yes: roster.filter((item) => item.vote_kind === "yes"),
    no: roster.filter((item) => item.vote_kind === "no"),
    none: roster.filter((item) => item.vote_kind == null),
  };

  return (
    <Dialog open={eventId != null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-lg rounded-2xl">
        <DialogHeader>
          <DialogTitle>{event?.title || t("share.portal.eventDetails")}</DialogTitle>
          <DialogDescription>
            {event
              ? STATUS_KEY[event.status]
                ? t(STATUS_KEY[event.status])
                : event.status
              : null}
          </DialogDescription>
        </DialogHeader>

        {isLoading ? (
          <p className="py-8 text-center text-sm text-muted-foreground">
            {t("share.portal.loading")}
          </p>
        ) : event ? (
          <>
            <div className="space-y-2 rounded-xl bg-muted/40 p-3 text-sm">
              <div>
                <p className="text-[11px] text-muted-foreground">
                  {t("share.portal.when")}
                </p>
                <p className="font-medium">
                  {formatDateTime(event.start_time, intlLocale)}
                  {event.end_time
                    ? ` – ${formatDateTime(event.end_time, intlLocale)}`
                    : ""}
                </p>
              </div>
              {event.location ? (
                <div>
                  <p className="text-[11px] text-muted-foreground">
                    {t("share.portal.where")}
                  </p>
                  <p className="font-medium">{event.location}</p>
                </div>
              ) : null}
              {event.description ? (
                <div>
                  <p className="text-[11px] text-muted-foreground">
                    {t("share.portal.description")}
                  </p>
                  <p className="text-muted-foreground">{event.description}</p>
                </div>
              ) : null}
            </div>

            {event.status === "open" ? (
              canRsvp ? (
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    className="h-9 rounded-lg"
                    disabled={processing}
                    onClick={() => void vote("yes")}
                  >
                    <CheckCircle2 className="mr-1.5 h-4 w-4" />
                    {t("share.portal.join")}
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    className="h-9 rounded-lg"
                    disabled={processing}
                    onClick={() => void vote("no")}
                  >
                    <XCircle className="mr-1.5 h-4 w-4" />
                    {t("share.portal.cantGo")}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="h-9 rounded-lg"
                    disabled={processing}
                    onClick={() => void unvote()}
                  >
                    {t("share.portal.undo")}
                  </Button>
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">
                  {t("share.portal.rsvpAccountOnly")}
                </p>
              )
            ) : null}

            <div className="space-y-3">
              <h3 className="text-xs font-semibold text-muted-foreground">
                {t("share.portal.attendees")}
              </h3>
              {roster.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  {t("share.portal.noAttendees")}
                </p>
              ) : (
                (
                  [
                    ["yes", t("share.portal.going")],
                    ["no", t("share.portal.declined")],
                    ["none", t("share.portal.noResponse")],
                  ] as const
                ).map(([kind, label]) =>
                  grouped[kind].length === 0 ? null : (
                    <div key={kind}>
                      <p className="text-[11px] font-medium text-muted-foreground">
                        {label} · {grouped[kind].length}
                      </p>
                      <ul className="mt-1 space-y-1">
                        {grouped[kind].map((item) => (
                          <li key={item.member_id} className="text-sm">
                            {item.name}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ),
                )
              )}
            </div>
          </>
        ) : (
          <p className="py-8 text-center text-sm text-muted-foreground">
            {t("share.portal.noEvents")}
          </p>
        )}
      </DialogContent>
    </Dialog>
  );
}
