"use client";

import { useEffect, useMemo, useState } from "react";

import { eventApi } from "@/components/events/api/event";
import type { EventListResponse } from "@/components/events/types/event";

const ACTIVE_STATUSES: ReadonlyArray<EventListResponse["status"]> = [
  "open",
  "voting_closed",
  "converted",
];

interface UseEventsByMonthResult {
  events: EventListResponse[];
  isLoading: boolean;
  error: Error | null;
}

export function useEventsByMonth(
  tenantId: string,
  monthAnchor: Date,
  // `null` = no filter (return all statuses). Empty array also = no filter.
  statuses: ReadonlyArray<EventListResponse["status"]> | null = null,
  // Bump to force a refetch (e.g. after creating/updating an event).
  refreshKey: number = 0,
): UseEventsByMonthResult {
  // Fetch the tenant's events once, then slice by visible month and status
  // locally. Switching month/filter is instant and never re-fires the API.
  const [allEvents, setAllEvents] = useState<EventListResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  const year = monthAnchor.getFullYear();
  const month = monthAnchor.getMonth();

  const { start, end } = useMemo(() => {
    // Match the 42-cell grid in EventsCalendar.buildMonthGrid so events on
    // spillover days (previous/next month shown at the edges of the grid)
    // still render. Without this, an event on Oct 1 would be hidden when
    // viewing September because the filter range starts at Sep 1.
    const first = new Date(year, month, 1);
    const mondayIndex = (first.getDay() + 6) % 7;
    const gridStart = new Date(first);
    gridStart.setDate(first.getDate() - mondayIndex);
    const gridEnd = new Date(gridStart);
    gridEnd.setDate(gridStart.getDate() + 42);
    return { start: gridStart, end: gridEnd };
  }, [year, month]);

  // Stable signature so useEffect only re-runs when the set actually changes.
  const statusKey = useMemo(
    () =>
      statuses === null
        ? "ALL"
        : [...statuses].sort().join(",") || "ALL",
    [statuses],
  );

  useEffect(() => {
    let cancelled = false;
    // Side-effect only: subscribe to async fetch result. State updates live in the
    // promise callbacks below (which is "external system → setState" — allowed).
    // Initial isLoading=true on first render; subsequent refetches will show the
    // previous data while the new fetch resolves.

    eventApi
      .list(tenantId, { page: 1, page_size: 200 })
      .then((res) => {
        if (cancelled) return;
        setAllEvents(res.items);
        setError(null);
        setIsLoading(false);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err : new Error(String(err)));
        setAllEvents([]);
        setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [tenantId, refreshKey]);

  const events = useMemo(() => {
    const allowed =
      statusKey === "ALL" ? null : new Set(statusKey.split(","));
    const filtered = allEvents.filter((ev) => {
      if (!ev.start_time) return false;
      if (allowed !== null && !allowed.has(ev.status)) return false;
      const t = new Date(ev.start_time);
      return t >= start && t < end;
    });
    filtered.sort((a, b) => {
      const at = a.start_time ? new Date(a.start_time).getTime() : 0;
      const bt = b.start_time ? new Date(b.start_time).getTime() : 0;
      return at - bt;
    });
    return filtered;
  }, [allEvents, start, end, statusKey]);

  return { events, isLoading, error };
}

// Keep the export named to avoid accidental unused-import churn elsewhere.
export { ACTIVE_STATUSES };
