"use client";

import { useEffect, useMemo, useRef } from "react";
import { createPortal } from "react-dom";
import gsap from "gsap";
import { CalendarPlus, Clock, X } from "lucide-react";

import { cn } from "@/lib/utils";
import { toIntlLocale } from "@/lib/i18n";
import type { AppLocale } from "@/lib/i18n";
import { useLocale } from "@/lib/locale-context";
import { EventStatusPill } from "@/components/events/EventStatusPill";
import { Button } from "@/components/ui/button";
import type { EventListResponse } from "@/lib/types";

interface Props {
  locale: AppLocale;
  selectedDate: Date | null;
  events: EventListResponse[];
  onClose: () => void;
  onEventClick: (event: EventListResponse) => void;
  onCreateClick: (date: Date) => void;
}

// Full 24-hour timeline (Google Calendar style).
const START_HOUR = 0;
const END_HOUR = 23;
const HOUR_HEIGHT = 64; // px per hour
const LABEL_COL = 64; // px reserved for hour labels on the left

function fmtDayHeader(d: Date, intlLocale: string): string {
  return new Intl.DateTimeFormat(intlLocale, {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(d);
}

function fmtHour(h: number, intlLocale: string): string {
  const d = new Date();
  d.setHours(h, 0, 0, 0);
  return new Intl.DateTimeFormat(intlLocale, {
    hour: "numeric",
    hour12: true,
  }).format(d);
}

function fmtTime(d: string, intlLocale: string): string {
  return new Date(d).toLocaleTimeString(intlLocale, { timeStyle: "short" });
}

interface EventLayout {
  ev: EventListResponse;
  top: number; // px from top of timeline body
  height: number; // px
}

// Returns the positioned layout for an event within the visible timeline.
function layoutEvent(ev: EventListResponse): EventLayout | null {
  if (!ev.start_time) return null;
  const start = new Date(ev.start_time);
  const startMin =
    (start.getHours() - START_HOUR) * 60 + start.getMinutes();
  if (startMin < 0) return null; // before window
  const end = ev.end_time ? new Date(ev.end_time) : null;
  let height: number;
  if (end) {
    const endMin = (end.getHours() - START_HOUR) * 60 + end.getMinutes();
    height = Math.max(28, endMin - startMin);
  } else {
    height = 60; // default 1h
  }
  return { ev, top: startMin, height };
}

export function DayPanel({
  locale,
  selectedDate,
  events,
  onClose,
  onEventClick,
  onCreateClick,
}: Props) {
  const { t } = useLocale();
  const intlLocale = toIntlLocale(locale);
  const panelRef = useRef<HTMLDivElement>(null);

  // Slide-in animation.
  useEffect(() => {
    const el = panelRef.current;
    if (!el || !selectedDate) return;
    const ctx = gsap.context(() => {
      gsap.from(el, {
        x: 24,
        opacity: 0,
        duration: 0.25,
        ease: "power2.out",
      });
    }, el);
    return () => ctx.revert();
  }, [selectedDate?.toISOString()]);

  const hours = useMemo(
    () =>
      Array.from(
        { length: END_HOUR - START_HOUR + 1 },
        (_, i) => START_HOUR + i,
      ),
    [],
  );
  const totalHeight = (END_HOUR - START_HOUR + 1) * HOUR_HEIGHT;

  const { timed, allDay, nowY } = useMemo(() => {
    const timedLayouts: EventLayout[] = [];
    const allDayList: EventListResponse[] = [];
    for (const ev of events) {
      const layout = layoutEvent(ev);
      if (layout) timedLayouts.push(layout);
      else allDayList.push(ev);
    }
    // Sort timed events by start time for consistent stacking.
    timedLayouts.sort((a, b) => a.top - b.top);

    // Current-time indicator (if viewing today).
    let y: number | null = null;
    if (selectedDate) {
      const now = new Date();
      const sameDay =
        now.getFullYear() === selectedDate.getFullYear() &&
        now.getMonth() === selectedDate.getMonth() &&
        now.getDate() === selectedDate.getDate();
      if (sameDay) {
        const mins = (now.getHours() - START_HOUR) * 60 + now.getMinutes();
        if (mins >= 0 && mins <= totalHeight) y = mins;
      }
    }
    return { timed: timedLayouts, allDay: allDayList, nowY: y };
  }, [events, selectedDate, totalHeight]);

  if (!selectedDate) return null;
  if (typeof document === "undefined") return null;

  const headerLabel = fmtDayHeader(selectedDate, intlLocale);

  // Click on an empty hour row → open create modal at that hour.
  const handleHourClick = (hour: number, minute: number) => {
    const d = new Date(selectedDate);
    d.setHours(hour, minute, 0, 0);
    onCreateClick(d);
  };

  // Style classes for events based on status — subtle tint + solid left stripe
  // for status visibility at low opacity (Google Calendar feel).
  const statusClasses: Record<EventListResponse["status"], string> = {
    open: "bg-primary/10 border-primary/30 border-l-primary hover:bg-primary/20",
    voting_closed:
      "bg-secondary/20 border-secondary/50 border-l-secondary-foreground hover:bg-secondary/30",
    converted:
      "bg-muted/40 border-border border-l-muted-foreground hover:bg-muted/60",
    cancelled: "bg-destructive/10 border-destructive/30 border-l-destructive hover:bg-destructive/20 line-through",
  };

  const panel = (
    <>
      {/* Mobile backdrop */}
      <button
        type="button"
        aria-label={t("common.cancel")}
        onClick={onClose}
        className="md:hidden fixed inset-0 z-40 bg-black/40 backdrop-blur-sm animate-in fade-in"
      />
      <aside
        ref={panelRef}
        className={cn(
          "fixed z-50 bg-background border-border shadow-2xl",
          // Mobile: bottom sheet
          "inset-x-0 bottom-0 max-h-[92vh] rounded-t-2xl border-t",
          "flex flex-col",
          // Desktop: right-side panel — matches DebtListPanel sizing (wider).
          "md:inset-y-0 md:right-0 md:left-auto md:top-0 md:bottom-0 md:w-full md:max-w-2xl md:max-h-none md:rounded-none md:rounded-l-2xl md:border-l md:border-t-0",
          "xl:max-w-3xl",
        )}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-3 p-5 border-b border-border bg-card">
          <div className="min-w-0">
            <p className="text-[11px] uppercase tracking-wide text-muted-foreground">
              {t("events.dayPanel.heading")}
            </p>
            <h3 className="text-base font-semibold truncate">
              {headerLabel}
            </h3>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="h-8 w-8 shrink-0"
            onClick={onClose}
            aria-label={t("common.cancel")}
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        {/* Quick-create row */}
        <div className="p-4 border-b border-border bg-card">
          <Button
            type="button"
            className="w-full h-10"
            onClick={() => handleHourClick(new Date().getHours(), 0)}
          >
            <CalendarPlus className="mr-2 h-4 w-4" />
            {t("events.dayPanel.create")}
          </Button>
        </div>

        {/* All-day strip (events without start_time) */}
        {allDay.length > 0 && (
          <div className="border-b border-border bg-muted/30 px-4 py-2 space-y-1.5">
            <p className="text-[10px] uppercase tracking-wide text-muted-foreground font-medium">
              {t("events.dayPanel.allDay")}
            </p>
            {allDay.map((ev) => (
              <button
                key={ev.id}
                type="button"
                onClick={() => onEventClick(ev)}
                className={cn(
                  "w-full text-left rounded-md border p-2 flex items-center justify-between gap-2 transition-colors",
                  statusClasses[ev.status],
                )}
              >
                <span className="truncate font-medium text-xs">{ev.title}</span>
                <EventStatusPill status={ev.status} />
              </button>
            ))}
          </div>
        )}

        {/* Timeline body */}
        <div className="flex-1 overflow-y-auto bg-background">
          {timed.length === 0 && allDay.length === 0 ? (
            <div className="text-sm text-muted-foreground text-center py-16 px-6">
              <Clock className="mx-auto h-8 w-8 mb-2 opacity-40" />
              {t("events.calendar.emptyDay")}
            </div>
          ) : (
            <div
              className="relative"
              style={{ height: `${totalHeight}px` }}
            >
              {/* Hour grid */}
              {hours.map((h, i) => (
                <div
                  key={h}
                  className="absolute left-0 right-0 flex border-t border-border/60"
                  style={{
                    top: `${i * HOUR_HEIGHT}px`,
                    height: `${HOUR_HEIGHT}px`,
                  }}
                >
                  {/* Hour label */}
                  <button
                    type="button"
                    onClick={() => handleHourClick(h, 0)}
                    className="shrink-0 text-[11px] text-muted-foreground pr-3 pt-1 text-right tabular-nums font-medium hover:text-foreground transition-colors"
                    style={{ width: `${LABEL_COL}px` }}
                  >
                    {i === 0 ? "" : fmtHour(h, intlLocale)}
                  </button>
                  {/* Click target for that hour */}
                  <button
                    type="button"
                    onClick={() => handleHourClick(h, 0)}
                    className="flex-1 hover:bg-muted/30 transition-colors"
                    aria-label={`Create event at ${fmtHour(h, intlLocale)}`}
                  />
                </div>
              ))}

              {/* Now-indicator */}
              {nowY != null && (
                <div
                  className="absolute left-0 right-0 z-10 pointer-events-none flex items-center"
                  style={{ top: `${nowY}px` }}
                >
                  <div className="shrink-0 flex justify-end pr-3" style={{ width: `${LABEL_COL}px` }}>
                    <span className="h-2.5 w-2.5 rounded-full bg-destructive ring-2 ring-background" />
                  </div>
                  <div className="flex-1 h-0.5 bg-destructive" />
                </div>
              )}

              {/* Positioned event blocks */}
              <div
                className="absolute"
                style={{
                  top: 0,
                  left: `${LABEL_COL}px`,
                  right: 6,
                  bottom: 0,
                }}
              >
                {timed.map(({ ev, top, height }) => (
                  <button
                    key={ev.id}
                    type="button"
                    onClick={() => onEventClick(ev)}
                    className={cn(
                      "absolute left-0 right-0 rounded-md border border-l-4 p-1.5 pl-2 text-left overflow-hidden transition-all hover:shadow-md leading-tight text-foreground",
                      statusClasses[ev.status],
                    )}
                    style={{ top: `${top}px`, height: `${height}px` }}
                  >
                    <div className="flex items-start justify-between gap-1.5 min-w-0">
                      <span className="text-xs font-semibold truncate">
                        {ev.title}
                      </span>
                      <EventStatusPill status={ev.status} />
                    </div>
                    <div className="text-[10px] text-muted-foreground mt-0.5 font-medium tabular-nums">
                      {fmtTime(ev.start_time!, intlLocale)}
                      {ev.end_time
                        ? ` – ${fmtTime(ev.end_time, intlLocale)}`
                        : ""}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </aside>
    </>
  );

  return createPortal(panel, document.body);
}
