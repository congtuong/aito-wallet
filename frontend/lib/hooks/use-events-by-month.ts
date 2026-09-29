"use client";

import { useEffect, useMemo, useState } from "react";

import { eventApi } from "@/lib/api";
import type { EventListResponse } from "@/lib/types";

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
): UseEventsByMonthResult {
  const [events, setEvents] = useState<EventListResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<Error | null>(null);

  const year = monthAnchor.getFullYear();
  const month = monthAnchor.getMonth();

  const { start, end } = useMemo(() => {
    const s = new Date(year, month, 1);
    const e = new Date(year, month + 1, 1);
    return { start: s, end: e };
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
        const allowed =
          statuses === null || statuses.length === 0
            ? null
            : new Set(statuses);
        const filtered = res.items.filter((ev) => {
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
        setEvents(filtered);
        setIsLoading(false);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setError(err instanceof Error ? err : new Error(String(err)));
        setEvents([]);
        setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [tenantId, year, month, start, end, statusKey, statuses]);

  return { events, isLoading, error };
}

// Keep the export named to avoid accidental unused-import churn elsewhere.
export { ACTIVE_STATUSES };
