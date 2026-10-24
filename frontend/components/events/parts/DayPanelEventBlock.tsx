"use client";

import { EventStatusPill } from "@/components/events/EventStatusPill";
import { cn } from "@/components/parts/helpers/utils";
import type { EventListResponse } from "@/components/events/types/event";
import {
  HOURS,
  ROW_HEIGHT_PX,
  STATUS_CLASSES,
  minutesOfDay,
} from "./day-panel-layout";

interface DayPanelEventBlockProps {
  ev: EventListResponse;
  left: number;
  onClick: () => void;
}

export function DayPanelEventBlock({
  ev,
  left,
  onClick,
}: DayPanelEventBlockProps) {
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
        "absolute rounded-md border border-l-4 px-2 py-1 text-left overflow-hidden leading-tight text-foreground transition-colors hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-1 focus-visible:ring-offset-background",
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
