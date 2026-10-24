"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
} from "react";

import { SidePanel } from "@/components/members/ui/side-panel";
import { useDelayedUnmount } from "@/components/events/hooks/use-delayed-unmount";
import { useLocale } from "@/components/members/context/locale-context";
import { toIntlLocale, type AppLocale } from "@/lib/i18n";
import type { EventListResponse } from "@/components/events/types/event";
import { DayPanelHeader } from "./parts/DayPanelHeader";
import { DayPanelCreateButton } from "./parts/DayPanelCreateButton";
import { DayPanelGrid } from "./parts/DayPanelGrid";
import {
  HOURS,
  MIN_DURATION_MIN,
  SNAP_MIN,
  dragRange,
  isSameLocalDay,
  minutesOfDay,
  type DragPreview,
} from "./parts/day-panel-layout";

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
  const [dragPreview, setDragPreview] = useState<DragPreview | null>(null);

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
      const startMin = dragStartMinRef.current;
      if (startMin == null) return;
      const min = snap(minuteFromY(e.clientY));
      setDragPreview(dragRange(startMin, min));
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

  const now = new Date();
  const isToday = isSameLocalDay(now, viewDate);
  const nowMinutes = minutesOfDay(now);

  return (
    <SidePanel
      open={selectedDate != null}
      onClose={onClose}
      showBackdrop
      ariaLabel={t("events.dayPanel.heading")}
      className="overflow-hidden"
    >
      <DayPanelHeader
        heading={t("events.dayPanel.heading")}
        headerLabel={headerLabel}
      />

      <DayPanelCreateButton
        label={t("events.dayPanel.create")}
        onCreate={() => {
          // Noon on the selected date — predictable mid-day slot. Better
          // than `new Date()` which can land on midnight and produce a
          // confusing 00:00 default in the create-event form.
          const start = new Date(viewDate);
          start.setHours(12, 0, 0, 0);
          const end = new Date(start.getTime() + 60 * 60 * 1000);
          onCreateClick(start, end);
        }}
      />

      <div
        ref={gridRef}
        className="relative flex-1 min-h-0 overflow-y-auto select-none bg-card"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerCancel}
      >
        <DayPanelGrid
          events={events}
          onEventClick={onEventClick}
          dragPreview={dragPreview}
          isToday={isToday}
          nowMinutes={nowMinutes}
        />
      </div>
    </SidePanel>
  );
}
