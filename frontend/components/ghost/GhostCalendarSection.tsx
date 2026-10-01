"use client";

import { useCallback, useEffect, useMemo, useState, type RefObject } from "react";
import { useRouter } from "next/navigation";
import gsap from "gsap";
import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  MapPin,
  Users,
} from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { SidePanel } from "@/components/ui/side-panel";
import { cn } from "@/lib/utils";
import { toIntlLocale, type AppLocale } from "@/lib/i18n";
import { useLocale } from "@/lib/locale-context";
import { useGsapContext } from "@/lib/motion/gsap-context";
import { E } from "@/lib/motion/tokens";
import { eventApi } from "@/lib/api";
import type { EventListResponse } from "@/lib/types";

// --- constants ----------------------------------------------------------

const CHIPS_PER_CELL = 3;

// --- helpers ------------------------------------------------------------

function startOfMonth(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), 1);
}
function addMonths(d: Date, n: number): Date {
  return new Date(d.getFullYear(), d.getMonth() + n, 1);
}
function isSameDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}
function isoKey(d: Date): string {
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
}
function startOfDay(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate());
}

/**
 * Chip colour for a ghost member.
 *   joined   -> emerald primary (the user's vote = yes wins over status)
 *   refused/cancelled -> destructive
 *   closed   -> muted secondary
 *   converted-> muted border
 *   open     -> primary blue (matches DayPanel's open class)
 */
function chipClass(ev: EventListResponse): string {
  if (ev.is_joined) {
    return "bg-emerald-500/15 text-emerald-700 border-emerald-500/30 hover:bg-emerald-500/25 dark:text-emerald-300";
  }
  switch (ev.status) {
    case "open":
      return "bg-primary/10 text-primary hover:bg-primary/20";
    case "voting_closed":
      return "bg-secondary text-secondary-foreground hover:bg-secondary/80";
    case "converted":
      return "border border-border bg-background text-foreground hover:bg-muted";
    case "cancelled":
      return "bg-destructive/10 text-destructive line-through";
  }
}

// --- main component -----------------------------------------------------

interface Props {
  tenantId: string;
}

/**
 * Read-only month calendar for the ghost dashboard.
 *   - Events fetched per-month (page_size=200 is enough for a typical month).
 *   - Colour the event chips by the viewer's vote (joined = emerald) so
 *     days the user has RSVP'd to stand out from neutral/voting-closed days.
 *   - Click a day -> SidePanel with that day's events.
 *   - Click an event in the side panel -> navigate to /share/events/[id]
 *     (full vote/retract page, which already exists and is ghost-aware).
 */
export function GhostCalendarSection({ tenantId }: Props) {
  const router = useRouter();
  const { t, locale } = useLocale() as {
    t: (k: string, opts?: Record<string, unknown>) => string;
    locale: AppLocale;
  };
  const intlLocale = toIntlLocale(locale);

  const [monthAnchor, setMonthAnchor] = useState<Date>(() =>
    startOfMonth(new Date()),
  );
  const [events, setEvents] = useState<EventListResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedDate, setSelectedDate] = useState<Date | null>(null);

  const fetchEvents = useCallback(
    async (anchor: Date) => {
      setLoading(true);
      setError(null);
      try {
        const page = await eventApi.list(tenantId, {
          page: 1,
          page_size: 200,
        });
        // Filter client-side to the visible month window — backend doesn't
        // accept a date range, and 200 is large enough that a month view
        // will never overflow.
        const start = startOfMonth(anchor).getTime();
        const end = addMonths(anchor, 1).getTime();
        const filtered = page.items.filter((ev) => {
          if (!ev.start_time) return false;
          const t = new Date(ev.start_time).getTime();
          return t >= start && t < end;
        });
        setEvents(filtered);
      } catch (err) {
        console.error("[Ghost] Calendar fetch error:", err);
        setError(t("ghost.portal.couldNotLoad"));
      } finally {
        setLoading(false);
      }
    },
    [tenantId, t],
  );

  useEffect(() => {
    void fetchEvents(monthAnchor);
  }, [fetchEvents, monthAnchor]);

  // Build the 42-cell grid.
  const cells = useMemo(() => {
    const today = new Date();
    const first = startOfMonth(monthAnchor);
    const mondayIndex = (first.getDay() + 6) % 7;
    const gridStart = new Date(first);
    gridStart.setDate(first.getDate() - mondayIndex);
    const out: { date: Date; inMonth: boolean; isToday: boolean; isoKey: string }[] =
      [];
    for (let i = 0; i < 42; i += 1) {
      const d = new Date(gridStart);
      d.setDate(gridStart.getDate() + i);
      out.push({
        date: d,
        inMonth: d.getMonth() === monthAnchor.getMonth(),
        isToday: isSameDay(d, today),
        isoKey: isoKey(d),
      });
    }
    return out;
  }, [monthAnchor]);

  // Group events by day for the grid.
  const grouped = useMemo(() => {
    const map = new Map<string, EventListResponse[]>();
    for (const ev of events) {
      if (!ev.start_time) continue;
      const d = new Date(ev.start_time);
      const key = isoKey(d);
      const bucket = map.get(key);
      if (bucket) bucket.push(ev);
      else map.set(key, [ev]);
    }
    return map;
  }, [events]);

  const monthLabel = useMemo(
    () =>
      new Intl.DateTimeFormat(intlLocale, {
        month: "long",
        year: "numeric",
      }).format(monthAnchor),
    [intlLocale, monthAnchor],
  );

  // Monday-first weekday labels.
  const weekdayLabels = useMemo(() => {
    return intlLocale.startsWith("vi")
      ? ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
      : ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  }, [intlLocale]);

  const dayEvents = useMemo(() => {
    if (!selectedDate) return [];
    const key = isoKey(selectedDate);
    return (grouped.get(key) ?? []).slice().sort((a, b) => {
      const at = a.start_time ? new Date(a.start_time).getTime() : 0;
      const bt = b.start_time ? new Date(b.start_time).getTime() : 0;
      return at - bt;
    });
  }, [grouped, selectedDate]);

  // Soft fade when month flips — matches EventsCalendar's animation pattern.
  // Wrapped in try/catch so any GSAP hiccup never trips the (public) error
  // boundary; cosmetic animation should never break the page.
  const ref = useGsapContext((ctx) => {
    try {
      const root = ctx.scope() as HTMLElement | null;
      if (!root) return;
      ctx.add(() => {
        gsap.from(root.querySelectorAll(".gcal-anim"), {
          y: 6,
          opacity: 0,
          duration: 0.35,
          ease: E.quart,
          stagger: 0.04,
        });
      });
    } catch (err) {
      console.warn("[Ghost] calendar fade skipped:", err);
    }
  }, [monthAnchor.getFullYear(), monthAnchor.getMonth()]);

  // Drop day selection if month flips away from it.
  useEffect(() => {
    if (!selectedDate) return;
    if (
      selectedDate.getFullYear() !== monthAnchor.getFullYear() ||
      selectedDate.getMonth() !== monthAnchor.getMonth()
    ) {
      setSelectedDate(null);
    }
  }, [monthAnchor, selectedDate]);

  const headerLabel = useMemo(() => {
    if (!selectedDate) return "";
    return new Intl.DateTimeFormat(intlLocale, {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    }).format(selectedDate);
  }, [intlLocale, selectedDate]);

  return (
    <>
      <Card className="border-2 border-border rounded-xl">
        <CardContent className="p-0">
          <div className="gcal-anim px-5 pt-5 pb-3 border-b border-border flex items-center gap-2">
            <CalendarDays className="h-4 w-4 text-muted-foreground" />
            <div className="min-w-0 flex-1">
              <h3 className="text-sm font-semibold text-foreground">
                {t("events.ghostCalendar.title")}
              </h3>
              <p className="text-xs text-muted-foreground truncate">
                {t("events.ghostCalendar.subtitle")}
              </p>
            </div>
          </div>

          <div className="gcal-anim flex items-center justify-between gap-2 px-5 pt-3">
            <h4 className="text-base font-semibold capitalize truncate">
              {monthLabel}
            </h4>
            <div className="flex items-center gap-1 shrink-0">
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-8 rounded-md"
                onClick={() => setMonthAnchor(addMonths(monthAnchor, -1))}
                aria-label={t("events.calendar.previous")}
              >
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-8 rounded-md"
                onClick={() => setMonthAnchor(startOfMonth(new Date()))}
              >
                {t("events.calendar.today")}
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-8 rounded-md"
                onClick={() => setMonthAnchor(addMonths(monthAnchor, 1))}
                aria-label={t("events.calendar.next")}
              >
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>

          {error && (
            <div className="mx-5 mt-3 text-sm text-destructive bg-destructive/10 border border-destructive/20 rounded-md p-3">
              {error}
            </div>
          )}

          <div
            ref={ref as RefObject<HTMLDivElement>}
            className="mx-4 lg:mx-5 my-3 rounded-lg border border-border overflow-hidden bg-background"
            aria-busy={loading || undefined}
          >
            <div className="grid grid-cols-7">
              {weekdayLabels.map((label) => (
                <div
                  key={label}
                  className="px-2 py-2 text-[11px] font-medium text-muted-foreground text-center border-b border-border bg-muted/30"
                >
                  {label}
                </div>
              ))}
              {cells.map((cell, i) => {
                const dayList = grouped.get(cell.isoKey) ?? [];
                const visible = dayList.slice(0, CHIPS_PER_CELL);
                const overflow = dayList.length - visible.length;
                const isRowEnd = (i + 1) % 7 === 0;
                const isSelected =
                  selectedDate != null && isSameDay(cell.date, selectedDate);
                return (
                  <button
                    type="button"
                    key={cell.isoKey}
                    onClick={() => setSelectedDate(startOfDay(cell.date))}
                    className={cn(
                      "min-h-[88px] md:min-h-[112px] lg:min-h-[128px] p-1.5 border-b border-border flex flex-col gap-1 text-left transition-colors",
                      !isRowEnd && "border-r",
                      !cell.inMonth && "bg-muted/20 text-muted-foreground/60",
                      cell.isToday && "bg-primary/5",
                      isSelected && "ring-2 ring-inset ring-primary",
                      "hover:bg-muted/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
                    )}
                  >
                    <div className="flex items-center justify-between">
                      <span
                        className={cn(
                          "text-xs font-medium tabular-nums inline-flex items-center justify-center min-w-5 h-5 rounded-full px-1",
                          cell.isToday &&
                            "bg-primary text-primary-foreground text-[11px]",
                        )}
                      >
                        {cell.date.getDate()}
                      </span>
                    </div>
                    <div className="flex flex-col gap-1 min-w-0">
                      {visible.map((ev) => (
                        <span
                          key={ev.id}
                          title={ev.title}
                          className={cn(
                            "text-[10px] leading-tight px-1.5 py-0.5 rounded-md text-left truncate border border-transparent",
                            chipClass(ev),
                          )}
                        >
                          {ev.title}
                        </span>
                      ))}
                      {overflow > 0 && (
                        <span className="text-[10px] text-muted-foreground px-1.5">
                          {t("events.calendar.moreChip", { n: overflow })}
                        </span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
            {events.length === 0 && !loading && !error && (
              <div className="text-center text-xs text-muted-foreground py-4 border-t border-border">
                {t("events.ghostCalendar.empty")}
              </div>
            )}
          </div>
        </CardContent>
      </Card>

      <SidePanel
        open={selectedDate != null}
        onClose={() => setSelectedDate(null)}
        ariaLabel={t("events.dayPanel.heading")}
      >
        <div className="flex items-start justify-between gap-3 p-5 border-b border-border">
          <div className="min-w-0">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">
              {t("events.dayPanel.heading")}
            </p>
            <h3 className="text-base font-semibold truncate">{headerLabel}</h3>
          </div>
        </div>

        {dayEvents.length === 0 ? (
          <div className="p-10 text-center text-sm text-muted-foreground">
            {t("events.calendar.emptyDay")}
          </div>
        ) : (
          <ul className="divide-y divide-border">
            {dayEvents.map((ev) => (
              <li key={ev.id} className="p-5">
                <button
                  type="button"
                  onClick={() =>
                    router.push(`/t/${tenantId}/share/events/${ev.id}`)
                  }
                  className="w-full text-left flex flex-col gap-1.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-md"
                >
                  <div className="flex items-center gap-2 flex-wrap">
                    <span
                      className={cn(
                        "inline-flex items-center text-[11px] font-semibold px-2 py-0.5 rounded-md",
                        chipClass(ev),
                      )}
                    >
                      {ev.title}
                    </span>
                    {ev.is_joined && (
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">
                        {t("events.vote.joined")}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-3 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1 tabular-nums">
                      <Users className="h-3.5 w-3.5" />
                      {ev.vote_count}
                    </span>
                    {ev.start_time && (
                      <span className="tabular-nums">
                        {new Intl.DateTimeFormat("en-GB", {
                          hour: "2-digit",
                          minute: "2-digit",
                          hour12: false,
                        }).format(new Date(ev.start_time))}
                      </span>
                    )}
                    {ev.location && (
                      <span className="inline-flex items-center gap-1 truncate">
                        <MapPin className="h-3.5 w-3.5" />
                        {ev.location}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-primary font-medium">
                    {t("events.ghostCalendar.viewAll")}
                  </p>
                </button>
              </li>
            ))}
          </ul>
        )}
      </SidePanel>
    </>
  );
}
