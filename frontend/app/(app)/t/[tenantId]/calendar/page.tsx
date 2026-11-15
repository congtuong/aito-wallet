"use client";

import { useCurrentTenantMember } from "@/lib/hooks/use-current-tenant-member";
import { use, useCallback, useEffect, useMemo, useState } from "react";
import { CalendarPlus, Rss } from "lucide-react";
import { toast } from "sonner";

import { EventsCalendar } from "@/components/events/EventsCalendar";
import { DayPanel } from "@/components/events/DayPanel";
import { EventModal } from "@/components/events/EventModal";
import { EventConvertSheet } from "@/components/events/EventConvertSheet";
import { SubscribeIcalDialog } from "@/components/events/SubscribeIcalDialog";
import { Button } from "@/components/members/ui/button";
import { useEventsByMonth } from "@/lib/hooks/use-events-by-month";
import { usePaginatedData } from "@/components/finance/hooks/use-paginated-data";
import { useLocale } from "@/components/members/context/locale-context";
import { eventApi } from "@/components/events/api/event";
import { memberApi } from "@/components/members/api/member";
import { cn } from "@/components/parts/helpers/utils";
import type { AppLocale } from "@/lib/i18n";
import type {
  EventDetailResponse,
  EventListResponse,
} from "@/components/events/types/event";
import type { MemberResponse } from "@/components/members/types/member";

type StatusKey = EventListResponse["status"];

const ALL_STATUSES: StatusKey[] = [
  "open",
  "voting_closed",
  "converted",
  "cancelled",
];

function startOfDay(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate());
}

function isoDayKey(d: Date): string {
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
}

export default function CalendarPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const { t, locale } = useLocale() as {
    t: (k: string, opts?: Record<string, unknown>) => string;
    locale: AppLocale;
  };

  const [monthAnchor, setMonthAnchor] = useState<Date>(() => {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });
  // Bumping this triggers useEventsByMonth to refetch via its dependency.
  const [refreshTick, setRefreshTick] = useState(0);
  const [selectedDate, setSelectedDate] = useState<Date | null>(null);
  const [statusFilter, setStatusFilter] = useState<Set<StatusKey>>(
    () => new Set(ALL_STATUSES),
  );

  const [subscribeOpen, setSubscribeOpen] = useState(false);

  const [modalMode, setModalMode] = useState<"create" | "view" | null>(null);
  const [modalEvent, setModalEvent] = useState<EventDetailResponse | null>(
    null,
  );
  const [modalPrefill, setModalPrefill] = useState<Date | null>(null);
  const [modalPrefillEnd, setModalPrefillEnd] = useState<Date | null>(null);
  const [modalLoading, setModalLoading] = useState(false);
  // The day the user was on when they kicked off the create flow. The
  // modal's back button restores this day so the user lands back in the
  // DayPanel they came from, not the bare month grid.
  const [modalSourceDate, setModalSourceDate] = useState<Date | null>(null);

  const [convertOpen, setConvertOpen] = useState(false);
  const [convertEvent, setConvertEvent] = useState<EventDetailResponse | null>(
    null,
  );

  // null = no filter when all 4 selected; otherwise subset.
  const statusesForHook: StatusKey[] | null = useMemo(
    () =>
      statusFilter.size === ALL_STATUSES.length ? null : [...statusFilter],
    [statusFilter],
  );

  const { events, isLoading, error } = useEventsByMonth(
    tenantId,
    monthAnchor,
    statusesForHook,
    refreshTick,
  );

  const members = usePaginatedData<MemberResponse>({
    fetcher: useCallback(
      (page, pageSize) => memberApi.list(tenantId, page, pageSize),
      [tenantId],
    ),
    deps: [tenantId],
    pageSize: 100,
  });

  const currentMember = useCurrentTenantMember(tenantId);

  const memberLookup = useMemo(
    () => Object.fromEntries(members.items.map((m) => [m.id, m])),
    [members.items],
  );

  // Events of the currently selected day, scoped to the visible month window.
  const dayEvents = useMemo(() => {
    if (!selectedDate) return [];
    const key = isoDayKey(selectedDate);
    return events
      .filter((ev) => {
        if (!ev.start_time) return false;
        const d = new Date(ev.start_time);
        return isoDayKey(d) === key;
      })
      .sort((a, b) => {
        const at = a.start_time ? new Date(a.start_time).getTime() : 0;
        const bt = b.start_time ? new Date(b.start_time).getTime() : 0;
        return at - bt;
      });
  }, [events, selectedDate]);

  // If user navigates to a different month, drop the day panel.
  // Only react to monthAnchor changes — NOT to selectedDate changes —
  // otherwise clicking a day in the next-month spillover of the grid
  // (rendered for visual continuity) immediately clears the selection
  // and the side panel never opens.
  useEffect(() => {
    if (!selectedDate) return;
    if (
      selectedDate.getFullYear() !== monthAnchor.getFullYear() ||
      selectedDate.getMonth() !== monthAnchor.getMonth()
    ) {
      setSelectedDate(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [monthAnchor.getFullYear(), monthAnchor.getMonth()]);

  const refresh = useCallback(() => {
    setRefreshTick((n) => n + 1);
  }, []);

  const handleDaySelect = (date: Date) => {
    setSelectedDate(startOfDay(date));
  };

  const handleCreateClick = (start: Date, end?: Date) => {
    setSelectedDate(null); // close DayPanel so modal gets the right edge
    setModalEvent(null);
    setModalPrefill(start);
    setModalPrefillEnd(end ?? null);
    setModalSourceDate(selectedDate);
    setModalMode("create");
  };

  const handleCreateFromHeader = () => {
    setSelectedDate(null);
    setModalEvent(null);
    // Default to tomorrow at 19:00 — most events are scheduled for an
    // evening slot, and starting from a future date makes the picker
    // affordance obvious (vs. always opening on "now").
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    tomorrow.setHours(19, 0, 0, 0);
    setModalPrefill(tomorrow);
    setModalPrefillEnd(null);
    setModalSourceDate(selectedDate);
    setModalMode("create");
  };

  const openEventInModal = useCallback(
    async (ev: EventListResponse) => {
      setSelectedDate(null); // close DayPanel so modal gets the right edge
      setModalLoading(true);
      try {
        const detail = await eventApi.get(tenantId, ev.id);
        setModalEvent(detail);
        setModalPrefill(null);
        setModalPrefillEnd(null);
        setModalSourceDate(selectedDate);
        setModalMode("view");
      } catch (err) {
        console.error(err);
        toast.error(t("events.modal.loadFailed"));
      } finally {
        setModalLoading(false);
      }
    },
    [tenantId, t, selectedDate],
  );

  const closeModal = useCallback(() => {
    setModalMode(null);
    setModalEvent(null);
    setModalPrefill(null);
    setModalPrefillEnd(null);
    setModalSourceDate(null);
  }, []);

  const refreshModalEvent = useCallback(async () => {
    const id = modalEvent?.id;
    if (!id) return;
    try {
      const detail = await eventApi.get(tenantId, id);
      setModalEvent(detail);
    } catch (err) {
      console.error(err);
      toast.error(t("events.modal.loadFailed"));
    }
  }, [tenantId, modalEvent?.id, t]);

  const backFromModal = useCallback(() => {
    // Restore the day panel the user came from, then drop the modal.
    if (modalSourceDate) setSelectedDate(modalSourceDate);
    setModalMode(null);
    setModalEvent(null);
    setModalPrefill(null);
    setModalPrefillEnd(null);
    setModalSourceDate(null);
  }, [modalSourceDate]);

  const handleRequestConvert = (detail: EventDetailResponse) => {
    setConvertEvent(detail);
    setConvertOpen(true);
    setModalMode(null);
    setModalEvent(null);
  };

  const toggleStatus = (key: StatusKey) => {
    setStatusFilter((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const allOn = statusFilter.size === ALL_STATUSES.length;
  const allOff = statusFilter.size === 0;

  return (
    <div className="space-y-4 pb-24">
      {/* Page header */}
      <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-3 bg-card rounded-xl border border-border p-4">
        <div className="space-y-0.5 min-w-0">
          <h1 className="text-xl font-semibold tracking-tight">
            {t("events.calendar.title")}
          </h1>
          <p className="text-sm text-muted-foreground">
            {t("events.calendar.subtitle")}
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <Button
            type="button"
            variant="outline"
            className="h-9 rounded-lg"
            onClick={() => setSubscribeOpen(true)}
          >
            <Rss className="mr-2 h-4 w-4" />
            {t("events.subscribe.button")}
          </Button>
          <Button
            type="button"
            className="h-9 rounded-lg"
            onClick={handleCreateFromHeader}
          >
            <CalendarPlus className="mr-2 h-4 w-4" />
            {t("events.newEvent")}
          </Button>
        </div>
      </div>

      {/* Status chip filter row */}
      <div className="flex flex-wrap items-center gap-2 px-1">
        <button
          type="button"
          onClick={() =>
            setStatusFilter(allOn ? new Set() : new Set(ALL_STATUSES))
          }
          data-active={allOn}
          className={cn(
            "h-8 px-3 rounded-full border border-border bg-muted/40 text-xs font-medium transition-colors",
            allOn
              ? "bg-foreground text-background border-foreground"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {t("events.statusFilter.all")}
        </button>
        {ALL_STATUSES.map((key) => {
          const active = statusFilter.has(key);
          return (
            <button
              key={key}
              type="button"
              onClick={() => toggleStatus(key)}
              data-active={active}
              className={cn(
                "h-8 px-3 rounded-full border border-border bg-muted/40 text-xs font-medium transition-colors",
                active
                  ? "text-foreground"
                  : "text-muted-foreground hover:text-foreground",
              )}
            >
              {t(
                `events.status.${key === "voting_closed" ? "votingClosed" : key}`,
              )}
            </button>
          );
        })}
        {allOff && (
          <span className="text-xs text-muted-foreground">
            {t("events.statusFilter.noneSelected")}
          </span>
        )}
      </div>

      {error && (
        <div className="text-sm text-destructive bg-destructive/10 border border-destructive/20 rounded-md p-3">
          {error.message}
        </div>
      )}

      <EventsCalendar
        tenantId={tenantId}
        locale={locale}
        monthAnchor={monthAnchor}
        onMonthChange={setMonthAnchor}
        events={events}
        loading={isLoading}
        selectedDate={selectedDate}
        onDaySelect={handleDaySelect}
        onEventClick={openEventInModal}
      />

      <DayPanel
        locale={locale}
        selectedDate={selectedDate}
        events={dayEvents}
        onClose={() => setSelectedDate(null)}
        onEventClick={openEventInModal}
        onCreateClick={handleCreateClick}
      />

      <EventModal
        open={modalMode !== null}
        mode={modalMode ?? "view"}
        tenantId={tenantId}
        event={modalEvent}
        prefillDate={modalPrefill}
        prefillEnd={modalPrefillEnd}
        currentMember={currentMember}
        memberLookup={memberLookup}
        locale={locale}
        onChanged={refresh}
        onRefreshEvent={refreshModalEvent}
        onClose={closeModal}
        onBack={modalSourceDate ? backFromModal : undefined}
        onRequestConvert={handleRequestConvert}
      />

      {modalLoading && (
        <div className="fixed inset-0 z-[400] bg-black/20 backdrop-blur-sm flex items-center justify-center text-sm text-muted-foreground pointer-events-none">
          {t("common.loading")}
        </div>
      )}

      {convertEvent && (
        <EventConvertSheet
          open={convertOpen}
          onOpenChange={(open) => {
            setConvertOpen(open);
            if (!open) setConvertEvent(null);
          }}
          tenantId={tenantId}
          event={convertEvent}
          members={members.items}
          onSuccess={() => {
            setConvertOpen(false);
            setConvertEvent(null);
            refresh();
          }}
        />
      )}

      <SubscribeIcalDialog
        open={subscribeOpen}
        onOpenChange={setSubscribeOpen}
        tenantId={tenantId}
      />
    </div>
  );
}
