import type { EventListResponse } from "@/components/events/types/event";

export const HOURS = 24;
export const ROW_HEIGHT_PX = 56; // each hour-row vertical pixels
export const LABEL_COL_PX = 64; // hour-label gutter width
export const SNAP_MIN = 15; // drag snap granularity
export const MIN_DURATION_MIN = 30; // minimum dragged event length

export const STATUS_CLASSES: Record<EventListResponse["status"], string> = {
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

/** Local-date minutes-from-midnight (avoids UTC drift from `toISOString`). */
export function minutesOfDay(d: Date): number {
  return d.getHours() * 60 + d.getMinutes();
}

/** True when both dates fall on the same local calendar day. */
export function isSameLocalDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

export interface DragPreview {
  startMin: number;
  endMin: number;
}

/**
 * Drag-to-create preview range between the press anchor and the current
 * pointer position — always at least MIN_DURATION_MIN long.
 */
export function dragRange(startMin: number, currentMin: number): DragPreview {
  const lo = Math.min(startMin, currentMin);
  const hi = Math.max(startMin, currentMin);
  return {
    startMin: lo,
    endMin: Math.max(lo + MIN_DURATION_MIN, hi),
  };
}

/**
 * Format an hour label as a 2-digit 24h number ("00", "06", "18").
 * Using `hour: "2-digit"` + `dayPeriod: false` (via omitting the field) so
 * vi-VN consistently shows "06" instead of "6 SA" / "18 CH". en-US keeps
 * the same shape so panels look identical across locales.
 */
export function hourLabel(hour: number): string {
  const sample = new Date(2026, 0, 1, hour, 0, 0, 0);
  return new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    hour12: false,
  }).format(sample);
}
