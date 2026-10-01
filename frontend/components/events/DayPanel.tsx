"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
} from "react";
import { CalendarPlus } from "lucide-react";

import { Button } from "@/components/ui/button";
import { SidePanel } from "@/components/ui/side-panel";
import { EventStatusPill } from "@/components/events/EventStatusPill";
import { useDelayedUnmount } from "@/lib/hooks/use-delayed-unmount";
import { useLocale } from "@/lib/locale-context";
import { toIntlLocale, type AppLocale } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import type { EventListResponse } from "@/lib/types";

// --- constants ----------------------------------------------------------

const HOURS = 24;
const ROW_HEIGHT_PX = 56; // each hour-row vertical pixels
const LABEL_COL_PX = 64; // hour-label gutter width
const SNAP_MIN = 15; // drag snap granularity
const MIN_DURATION_MIN = 30; // minimum dragged event length

const STATUS_CLASSES: Record<EventListResponse["status"], string> = {
  // Opacities tuned for both light and dark themes — higher alpha keeps
  // event blocks readable on white backgrounds (light mode), while still
  // muted enough on dark.
  open: "bg-primary/15 border-primary/60 border-l-primary hover:bg-primary/25",
  voting_closed:
    "bg-secondary/30 border-secondary/70 border-l-secondary-foreground hover:bg-secondary/40",
  converted:
    "bg-muted/60 border-border border-l-muted-foreground hover:bg-muted/80",
  cancelled:
    "bg-destructive/15 border-destructive/60 border-l-destructive hover:bg-destructive/25 line-through",
};

// --- helpers ------------------------------------------------------------

/** Local-date minutes-from-midnight (avoids UTC drift from `toISOString`). */
function minutesOfDay(d: Date): number {
  return d.getHours() * 60 + d.getMinutes();
}

/**
 * Format an hour label as a 2-digit 24h number ("00", "06", "18").
 * Using `hour: "2-digit"` + `dayPeriod: false` (via omitting the field) so
 * vi-VN consistently shows "06" instead of "6 SA" / "18 CH". en-US keeps
 * the same shape so panels look identical across locales.
 */
function hourLabel(hour: number): string {
  const sample = new Date(2026, 0, 1, hour, 0, 0, 0);
  return new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    hour12: false,
  }).format(sample);
}

// --- main component -------------------------------------------------------

export function DayPanel({
  locale,
  selectedDate,
  events,
  onClose,
  onEventClick,
  onCreateClick,
}: {
  locale: AppLocale;
  selectedDate: Date | null;
  events: EventListResponse[];
  onClose: () => void;
  onEventClick: (event: EventListResponse) => void;
  onCreateClick: (start: Date, end?: Date) => void;
}) {
  const { t } = useLocale();
  const intlLocale = toIntlLocale(locale);

  // Keep mounted through SidePanel exit animation.
  const keepMounted = useDelayedUnmount(selectedDate != null);

  // Local "view date" so re-opening on a different day re-renders cleanly.
  const [viewDate, setViewDate] = useState<Date | null>(selectedDate);
  useEffect(() => {
    if (selectedDate !== null && selectedDate !== viewDate) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setViewDate(selectedDate);
    }
  }, [selectedDate, viewDate]);

  const headerLabel = useMemo(() => {
    if (!viewDate) return "";
    return new Intl.DateTimeFormat(intlLocale, {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    }).format(viewDate);
  }, [intlLocale, viewDate]);

  // Drag-to-create state — held in refs so the pointer handlers don't
  // re-bind on every state change. UI mirrors via state for the preview.
  const gridRef = useRef<HTMLDivElement | null>(null);
  const dragStartMinRef = useRef<number | null>(null);
  const [dragPreview, setDragPreview] = useState<{
    startMin: number;
    endMin: number;
  } | null>(null);

  const snap = useCallback((minutes: number) => {
    return Math.round(minutes / SNAP_MIN) * SNAP_MIN;
  }, []);

  const minuteFromY = useCallback((clientY: number): number => {
    const el = gridRef.current;
    if (!el) return 0;
    const rect = el.getBoundingClientRect();
    const offset = clientY - rect.top + el.scrollTop;
    const total = el.scrollHeight; // full content height (always HOURS*ROW_HEIGHT_PX)
    const clamped = Math.max(0, Math.min(offset, total));
    return (clamped / total) * (HOURS * 60);
  }, []);

  const handlePointerDown = useCallback(
    (e: ReactPointerEvent<HTMLDivElement>) => {
      if (e.button !== 0) return;
      // Skip drag-to-create when the press lands on an existing event
      // block — the button's own onClick is the canonical handler for
      // opening the event (view/edit) panel.
      const target = e.target as HTMLElement | null;
      if (target?.closest("[data-event-block]")) return;
      const el = e.currentTarget;
      const min = snap(minuteFromY(e.clientY));
      dragStartMinRef.current = min;
      setDragPreview({ startMin: min, endMin: min + MIN_DURATION_MIN });
      try {
        el.setPointerCapture(e.pointerId);
      } catch {
        // JSDOM doesn't implement pointer capture — safe to ignore.
      }
    },
    [minuteFromY, snap],
  );

  const handlePointerMove = useCallback(
    (e: ReactPointerEvent<HTMLDivElement>) => {
      if (dragStartMinRef.current == null) return;
      const min = snap(minuteFromY(e.clientY));
      const lo = Math.min(dragStartMinRef.current, min);
      const hi = Math.max(dragStartMinRef.current, min);
      setDragPreview({
        startMin: lo,
        endMin: Math.max(lo + MIN_DURATION_MIN, hi),
      });
    },
    [minuteFromY, snap],
  );

  const handlePointerUp = useCallback(
    (e: ReactPointerEvent<HTMLDivElement>) => {
      if (dragStartMinRef.current == null) return;
      const startMin = dragPreview?.startMin ?? dragStartMinRef.current;
      const endMin = Math.max(
        dragStartMinRef.current + MIN_DURATION_MIN,
        dragPreview?.endMin ?? dragStartMinRef.current + MIN_DURATION_MIN,
      );
      dragStartMinRef.current = null;
      setDragPreview(null);
      try {
        e.currentTarget.releasePointerCapture(e.pointerId);
      } catch {
        // already released
      }
      if (!viewDate) return;
      const start = new Date(viewDate);
      start.setHours(0, startMin, 0, 0);
      const end = new Date(viewDate);
      end.setHours(0, endMin, 0, 0);
      onCreateClick(start, end);
    },
    [dragPreview, onCreateClick, viewDate],
  );

  const handlePointerCancel = useCallback(() => {
    dragStartMinRef.current = null;
    setDragPreview(null);
  }, []);

  if (!keepMounted || !viewDate) return null;

  const hours = Array.from({ length: HOURS }, (_, i) => i);
  const now = new Date();
  const isToday =
    now.getFullYear() === viewDate.getFullYear() &&
    now.getMonth() === viewDate.getMonth() &&
    now.getDate() === viewDate.getDate();
  const nowMinutes = minutesOfDay(now);

  return (
    <SidePanel
      open={selectedDate != null}
      onClose={onClose}
      showBackdrop
      ariaLabel={t("events.dayPanel.heading")}
      className="overflow-hidden"
    >
      <div className="flex items-start justify-between gap-3 p-5 border-b border-border">
        <div className="min-w-0 pr-10">
          <p className="text-[11px] uppercase tracking-wide text-muted-foreground">
            {t("events.dayPanel.heading")}
          </p>
          <h3 className="text-base font-semibold truncate">{headerLabel}</h3>
        </div>
      </div>

      <div className="p-4 border-b border-border">
        <Button
          type="button"
          className="w-full h-10"
          onClick={() => {
            // Noon on the selected date — predictable mid-day slot. Better
            // than `new Date()` which can land on midnight and produce a
            // confusing 00:00 default in the create-event form.
            const start = new Date(viewDate);
            start.setHours(12, 0, 0, 0);
            const end = new Date(start.getTime() + 60 * 60 * 1000);
            onCreateClick(start, end);
          }}
        >
          <CalendarPlus className="mr-2 h-4 w-4" />
          {t("events.dayPanel.create")}
        </Button>
      </div>

      <div
        ref={gridRef}
        className="relative flex-1 min-h-0 overflow-y-auto select-none bg-card"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerCancel}
      >
        <div className="relative" style={{ height: HOURS * ROW_HEIGHT_PX }}>
          {/* Hour labels (sticky-left gutter) */}
          <div
            className="absolute left-0 top-0 bottom-0 border-r border-border bg-card z-10"
            style={{ width: LABEL_COL_PX }}
          >
            {hours.map((h) => (
              <div
                key={h}
                className="absolute left-0 right-0 px-2 text-[10px] text-foreground/70 font-medium tabular-nums"
                style={{ top: h * ROW_HEIGHT_PX, height: ROW_HEIGHT_PX }}
              >
                {hourLabel(h)}
              </div>
            ))}
          </div>

          {/* Hour grid lines */}
          <div
            className="absolute top-0 bottom-0 right-0"
            style={{ left: LABEL_COL_PX }}
          >
            {hours.map((h) => (
              <div
                key={h}
                className="absolute left-0 right-0 border-t border-border/80"
                style={{ top: h * ROW_HEIGHT_PX }}
              />
            ))}
          </div>

          {/* Event blocks */}
          {events.map((ev) => (
            <EventBlock
              key={ev.id}
              ev={ev}
              left={LABEL_COL_PX}
              onClick={() => onEventClick(ev)}
            />
          ))}

          {/* Drag preview overlay */}
          {dragPreview && (
            <div
              aria-hidden
              className="pointer-events-none absolute rounded-md border-2 border-dashed border-primary bg-primary/15 z-20"
              style={{
                left: LABEL_COL_PX + 6,
                right: 6,
                top: (dragPreview.startMin / (HOURS * 60)) * HOURS * ROW_HEIGHT_PX,
                height:
                  ((dragPreview.endMin - dragPreview.startMin) /
                    (HOURS * 60)) *
                  HOURS *
                  ROW_HEIGHT_PX,
              }}
            />
          )}

          {/* Now indicator */}
          {isToday && (
            <div
              aria-hidden
              className="absolute z-30 pointer-events-none"
              style={{
                left: LABEL_COL_PX - 6,
                right: 0,
                top: (nowMinutes / (HOURS * 60)) * HOURS * ROW_HEIGHT_PX,
              }}
            >
              <div className="h-0.5 bg-destructive" />
              <div className="h-2 w-2 -mt-[3px] rounded-full bg-destructive" />
            </div>
          )}
        </div>
      </div>
    </SidePanel>
  );
}

// --- event block --------------------------------------------------------

interface EventBlockProps {
  ev: EventListResponse;
  left: number;
  onClick: () => void;
}

function EventBlock({ ev, left, onClick }: EventBlockProps) {
  if (!ev.start_time) return null;
  const start = new Date(ev.start_time);
  const end = ev.end_time ? new Date(ev.end_time) : null;
  if (Number.isNaN(start.getTime())) return null;

  // Position math: minutes-of-day × pixels-per-minute.
  //   1 minute = ROW_HEIGHT_PX / 60 px.
  // Both the grid lines AND the event top/height use this ratio, so an
  // event at 18:30 lands exactly half-way between the 18 and 19 hour lines.
  const PIXELS_PER_MIN = ROW_HEIGHT_PX / 60;

  const startMin = minutesOfDay(start);

  // End time: clamp to the displayed day so cross-midnight events truncate
  // visually at 24:00 instead of wrapping back to 00:00. If end is missing
  // default to 1h duration.
  let endMin: number;
  if (end && !Number.isNaN(end.getTime())) {
    const sameDay =
      start.getFullYear() === end.getFullYear() &&
      start.getMonth() === end.getMonth() &&
      start.getDate() === end.getDate();
    endMin = sameDay ? minutesOfDay(end) : HOURS * 60;
  } else {
    endMin = startMin + 60;
  }
  // Always render at least 30 min so the block stays tappable.
  endMin = Math.max(endMin, startMin + 30);

  const top = startMin * PIXELS_PER_MIN;
  const height = (endMin - startMin) * PIXELS_PER_MIN;

  // Display the same local time the position math reads — `en-GB` forces a
  // 24-hour clock so the text can never disagree with the row it sits on.
  const fmt = new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });

  return (
    <button
      type="button"
      onClick={onClick}
      data-event-block
      className={cn(
        "absolute rounded-md border border-l-4 px-2 py-1 text-left overflow-hidden leading-tight text-foreground transition-all hover:shadow-md",
        STATUS_CLASSES[ev.status],
      )}
      style={{
        left: left + 4,
        right: 6,
        top,
        height,
      }}
    >
      <div className="flex items-start justify-between gap-1.5 min-w-0">
        <span className="text-xs font-semibold truncate flex-1">
          {ev.title}
        </span>
        <EventStatusPill status={ev.status} />
      </div>
      <p className="text-[10px] text-muted-foreground mt-0.5 tabular-nums">
        {fmt.format(start)}
        {end && !Number.isNaN(end.getTime())
          ? ` – ${fmt.format(end)}`
          : ""}
      </p>
    </button>
  );
}
