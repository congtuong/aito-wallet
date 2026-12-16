"use client";

import { useLayoutEffect, useMemo, useRef } from "react";
import gsap from "gsap";
import { CalendarDays, ChevronLeft, ChevronRight } from "lucide-react";

import { cn } from "@/components/parts/helpers/utils";
import { toIntlLocale } from "@/lib/i18n";
import type { AppLocale } from "@/lib/i18n";
import { useLocale } from "@/components/members/context/locale-context";
import { Button } from "@/components/members/ui/button";
import { E } from "@/lib/motion/tokens";
import { whenMotionAllowed } from "@/components/motion/when-motion-allowed";
import type { EventListResponse } from "@/components/events/types/event";

// Monday-first weekday labels per locale. Intl.DateTimeFormat yields
// locale-native forms ("Th 2" for vi) but the local convention is the short
// "T2" / "CN" style, so we hardcode the labels instead of round-tripping Intl.
const WEEKDAY_LABELS: Record<AppLocale, readonly string[]> = {
  en: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
  vi: ["T2", "T3", "T4", "T5", "T6", "T7", "CN"],
};

const CHIPS_PER_CELL = 3;

type StatusKey = EventListResponse["status"];

interface Props {
  tenantId: string;
  locale: AppLocale;
  monthAnchor: Date;
  onMonthChange: (next: Date) => void;
  events: EventListResponse[];
  loading: boolean;
  /** Changes when the visible status filter changes, so the grid replays its
   *  reveal without an extra pass when the initial fetch lands. */
  filterKey?: string;
  selectedDate?: Date | null;
  onDaySelect?: (date: Date) => void;
  onEventClick?: (event: EventListResponse) => void;
}

interface DayCell {
  date: Date;
  inMonth: boolean;
  isToday: boolean;
  isoKey: string;
}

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

// Returns 42 cells (6 rows × 7 days), Monday-first, covering the full month
// grid including leading/trailing spillover from neighbouring months.
function buildMonthGrid(monthAnchor: Date, today: Date): DayCell[] {
  const first = startOfMonth(monthAnchor);
  // getDay() returns 0=Sunday; convert to Monday-first index (0=Mon..6=Sun).
  const mondayIndex = (first.getDay() + 6) % 7;
  const gridStart = new Date(first);
  gridStart.setDate(first.getDate() - mondayIndex);

  const cells: DayCell[] = [];
  for (let i = 0; i < 42; i += 1) {
    const d = new Date(gridStart);
    d.setDate(gridStart.getDate() + i);
    cells.push({
      date: d,
      inMonth: d.getMonth() === monthAnchor.getMonth(),
      isToday: isSameDay(d, today),
      isoKey: `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`,
    });
  }
  return cells;
}

function groupEventsByDay(
  events: EventListResponse[],
): Map<string, EventListResponse[]> {
  const map = new Map<string, EventListResponse[]>();
  for (const ev of events) {
    if (!ev.start_time) continue;
    const d = new Date(ev.start_time);
    const key = `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
    const bucket = map.get(key);
    if (bucket) bucket.push(ev);
    else map.set(key, [ev]);
  }
  return map;
}

function statusChipClass(status: StatusKey): string {
  switch (status) {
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

export function EventsCalendar({
  locale,
  monthAnchor,
  onMonthChange,
  events,
  loading,
  filterKey = "all",
  selectedDate,
  onDaySelect,
  onEventClick,
}: Props) {
  const { t } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const containerRef = useRef<HTMLDivElement>(null);

  const today = useMemo(() => new Date(), []);
  const cells = useMemo(
    () => buildMonthGrid(monthAnchor, today),
    [monthAnchor, today],
  );
  const grouped = useMemo(() => groupEventsByDay(events), [events]);

  const monthLabel = useMemo(() => {
    return new Intl.DateTimeFormat(intlLocale, {
      month: "long",
      year: "numeric",
    }).format(monthAnchor);
  }, [intlLocale, monthAnchor]);

  const weekdayLabels = WEEKDAY_LABELS[locale];
  const anchorYear = monthAnchor.getFullYear();
  const anchorMonth = monthAnchor.getMonth();

  // Subtle fade when month or status filter changes; no per-cell stagger
  // (42 cells too noisy). Data arrival alone does not replay the reveal.
  useLayoutEffect(() => whenMotionAllowed(() => {
    const root = containerRef.current;
    if (!root) return;
    const ctx = gsap.context(() => {
      gsap.from(root.querySelectorAll(".cal-anim"), {
        y: 6,
        opacity: 0,
        duration: 0.35,
        ease: E.quart,
        stagger: 0.03,
      });
    }, root);
    return () => ctx.revert();
  }), [anchorYear, anchorMonth, filterKey]);

  return (
    <div ref={containerRef} className="space-y-4">
      <div className="cal-anim flex items-center justify-between gap-3 px-1">
        <div className="flex items-center gap-2 min-w-0">
          <CalendarDays className="h-4 w-4 text-primary shrink-0" />
          <h2 className="text-base font-semibold capitalize truncate">
            {monthLabel}
          </h2>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 rounded-md"
            onClick={() => onMonthChange(addMonths(monthAnchor, -1))}
            aria-label={t("events.calendar.previous")}
          >
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 rounded-md"
            onClick={() => onMonthChange(startOfMonth(new Date()))}
          >
            {t("events.calendar.today")}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-8 rounded-md"
            onClick={() => onMonthChange(addMonths(monthAnchor, 1))}
            aria-label={t("events.calendar.next")}
          >
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      </div>

      <div
        className="cal-anim rounded-xl border border-border overflow-hidden bg-card"
        aria-busy={loading || undefined}
      >
        <div
          role="grid"
          aria-label={t("events.calendar.title")}
          className="grid grid-cols-7"
        >
          {weekdayLabels.map((label) => (
            <div
              key={label}
              role="columnheader"
              className="px-2 py-2 text-[11px] font-medium text-muted-foreground text-center border-b border-border bg-muted/30"
            >
              {label}
            </div>
          ))}

          {cells.map((cell, i) => {
            const dayEvents = grouped.get(cell.isoKey) ?? [];
            const visible = dayEvents.slice(0, CHIPS_PER_CELL);
            const overflow = dayEvents.length - visible.length;
            const isRowEnd = (i + 1) % 7 === 0;
            const isSelected =
              selectedDate != null && isSameDay(cell.date, selectedDate);
            return (
              <button
                type="button"
                key={cell.isoKey}
                role="gridcell"
                aria-current={cell.isToday ? "date" : undefined}
                onClick={() => onDaySelect?.(cell.date)}
                className={cn(
                  "min-h-[88px] md:min-h-[112px] p-1.5 border-b border-border flex flex-col gap-1 text-left transition-colors",
                  !isRowEnd && "border-r",
                  !cell.inMonth && "bg-muted/20 text-muted-foreground/60",
                  cell.isToday && "bg-primary/5",
                  isSelected && "ring-2 ring-inset ring-primary",
                  onDaySelect &&
                    "hover:bg-muted/40 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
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
                      role="button"
                      tabIndex={0}
                      onClick={(e) => {
                        e.stopPropagation();
                        onEventClick?.(ev);
                      }}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          e.stopPropagation();
                          onEventClick?.(ev);
                        }
                      }}
                      className={cn(
                        "flex items-center gap-1 text-[10px] leading-tight px-1.5 py-0.5 rounded-md text-left truncate transition-colors",
                        statusChipClass(ev.status),
                      )}
                      title={`${ev.title} · ${ev.vote_count} ${t("events.detail.voters")}`}
                    >
                      <span className="hidden min-w-0 flex-1 truncate sm:inline">
                        {ev.title}
                      </span>
                      <span
                        className="min-w-0 flex-1 truncate sm:hidden"
                        aria-hidden="true"
                      >
                        ●
                      </span>
                      <span className="shrink-0 tabular-nums opacity-70">
                        {ev.vote_count}
                      </span>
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
      </div>
    </div>
  );
}
