"use client";

import type { EventListResponse } from "@/components/events/types/event";
import { DayPanelEventBlock } from "./DayPanelEventBlock";
import {
  HOURS,
  LABEL_COL_PX,
  ROW_HEIGHT_PX,
  hourLabel,
  type DragPreview,
} from "./day-panel-layout";

interface DayPanelGridProps {
  events: EventListResponse[];
  onEventClick: (event: EventListResponse) => void;
  dragPreview: DragPreview | null;
  isToday: boolean;
  nowMinutes: number;
}

export function DayPanelGrid({
  events,
  onEventClick,
  dragPreview,
  isToday,
  nowMinutes,
}: DayPanelGridProps) {
  const hours = Array.from({ length: HOURS }, (_, i) => i);

  return (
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
        <DayPanelEventBlock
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
  );
}
